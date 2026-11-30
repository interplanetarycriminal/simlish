// Runs the shared door contract against every placed door in a play-in-editor session and writes raw telemetry.
// These tests never judge the door. They only fail when the harness itself could not observe it.

#include "Components/StaticMeshComponent.h"
#include "DoorControl.h"
#include "DynamicRHI.h"
#include "Editor.h"
#include "Engine/Blueprint.h"
#include "Engine/Engine.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "EngineUtils.h"
#include "HAL/FileManager.h"
#include "Kismet2/CompilerResultsLog.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Misc/App.h"
#include "Misc/AutomationTest.h"
#include "Misc/EngineVersion.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "Misc/SecureHash.h"
#include "Modules/ModuleManager.h"
#include "Serialization/JsonReader.h"
#include "Serialization/JsonSerializer.h"
#include "Tests/AutomationCommon.h"
#include "Tests/AutomationEditorCommon.h"

namespace DoorContract
{

static const TCHAR* LevelPath = TEXT("/Game/DoorLevel");
static const TCHAR* Implementations[] = {
	TEXT("unreal-cpp"), TEXT("unreal-blueprint"), TEXT("unreal-cpp-open85"), TEXT("unreal-cpp-double-event"),
	TEXT("unreal-cpp-reset-velocity"), TEXT("unreal-blueprint-no-reverse")
};
static const TCHAR* StateNames[] = { TEXT("closed"), TEXT("opening"), TEXT("open"), TEXT("closing") };

struct FInput
{
	int32 Tick = 0;
	FString Action;
	double Value = 0.0;
};

struct FScenario
{
	FString Id;
	int32 Ticks = 0;
	TArray<double> Pattern;
	TArray<FInput> Inputs;
	double Dt(int32 Tick) const { return Pattern[Tick % Pattern.Num()]; }
};

static FString Option(const TCHAR* Key)
{
	FString Value;
	FParse::Value(FCommandLine::Get(), Key, Value);
	return Value;
}

static TArray<FScenario> LoadScenarios()
{
	TArray<FScenario> Out;
	FString Text;
	TSharedPtr<FJsonObject> Root;
	if (!FFileHelper::LoadFileToString(Text, *Option(TEXT("DoorContract="))) ||
		!FJsonSerializer::Deserialize(TJsonReaderFactory<>::Create(Text), Root) || !Root.IsValid())
	{
		return Out;
	}
	for (const TSharedPtr<FJsonValue>& Item : Root->GetArrayField(TEXT("scenarios")))
	{
		const TSharedPtr<FJsonObject> Object = Item->AsObject();
		FScenario S;
		S.Id = Object->GetStringField(TEXT("id"));
		S.Ticks = int32(Object->GetNumberField(TEXT("ticks")));
		for (const TSharedPtr<FJsonValue>& Fraction : Object->GetArrayField(TEXT("dt_pattern")))
		{
			const TArray<TSharedPtr<FJsonValue>>& Pair = Fraction->AsArray();
			S.Pattern.Add(Pair[0]->AsNumber() / Pair[1]->AsNumber());
		}
		for (const TSharedPtr<FJsonValue>& InputValue : Object->GetArrayField(TEXT("inputs")))
		{
			const TSharedPtr<FJsonObject> InputObject = InputValue->AsObject();
			FInput Input;
			Input.Tick = int32(InputObject->GetNumberField(TEXT("tick")));
			Input.Action = InputObject->GetStringField(TEXT("action"));
			InputObject->TryGetNumberField(TEXT("angle_deg"), Input.Value);
			S.Inputs.Add(Input);
		}
		Out.Add(S);
	}
	return Out;
}

static AActor* FindDoor(UWorld* World, const FString& Tag)
{
	for (TActorIterator<AActor> It(World); It; ++It)
	{
		if (It->ActorHasTag(FName(*Tag)))
		{
			return *It;
		}
	}
	return nullptr;
}

template <typename T>
static T* FindPart(const AActor* Actor, const TCHAR* Name)
{
	TInlineComponentArray<T*> Parts(Actor);
	for (T* Part : Parts)
	{
		if (Part->GetFName() == FName(Name))
		{
			return Part;
		}
	}
	return nullptr;
}

/** The state the implementation reports. It is recorded beside the transforms, never instead of them. */
static int32 ReportedState(const AActor* Actor)
{
	const FName Name(TEXT("DoorState"));
	if (const FIntProperty* Property = FindFProperty<FIntProperty>(Actor->GetClass(), Name))
	{
		return Property->GetPropertyValue_InContainer(Actor);
	}
	for (const UActorComponent* Component : Actor->GetComponents())
	{
		if (const FIntProperty* Property = Component ? FindFProperty<FIntProperty>(Component->GetClass(), Name) : nullptr)
		{
			return Property->GetPropertyValue_InContainer(Component);
		}
	}
	return -1;
}

static FString Sha1(const FString& File)
{
	TArray<uint8> Bytes;
	if (!FFileHelper::LoadFileToArray(Bytes, *File))
	{
		return FString();
	}
	FSHAHash Hash;
	FSHA1::HashBuffer(Bytes.GetData(), Bytes.Num(), Hash.Hash);
	return Hash.ToString().ToLower();
}

/** Files this process really loaded: the two module binaries and the saved packages. */
static FString LoadedFiles()
{
	TArray<FString> Files;
	Files.Add(FModuleManager::Get().GetModuleFilename(TEXT("DoorLab")));
	Files.Add(FModuleManager::Get().GetModuleFilename(TEXT("DoorLabEditor")));
	Files.Add(FPackageName::LongPackageNameToFilename(TEXT("/Game/BP_Door"), FPackageName::GetAssetPackageExtension()));
	Files.Add(FPackageName::LongPackageNameToFilename(TEXT("/Game/BP_DoorNoReverse"), FPackageName::GetAssetPackageExtension()));
	Files.Add(FPackageName::LongPackageNameToFilename(LevelPath, FPackageName::GetMapPackageExtension()));
	FString Out;
	for (const FString& File : Files)
	{
		Out += FString::Printf(TEXT("%s{\"name\": \"%s\", \"sha1\": \"%s\"}"), Out.IsEmpty() ? TEXT("") : TEXT(", "), *FPaths::GetCleanFilename(File), *Sha1(File));
	}
	return Out;
}

/** Rounded to a fixed number of decimals, without trailing zeros. */
static FString Num(double Value, int32 Decimals)
{
	const double Scale = FMath::Pow(10.0, double(Decimals));
	FString Text = FString::Printf(TEXT("%.6f"), FMath::RoundToDouble(Value * Scale) / Scale);
	while (Text.EndsWith(TEXT("0")))
	{
		Text.LeftChopInline(1);
	}
	Text.RemoveFromEnd(TEXT("."));
	return Text == TEXT("-0") ? FString(TEXT("0")) : Text;
}

static FString Iso(const FDateTime& Utc)
{
	return Utc.ToIso8601();
}

/** Everything recorded so far, per implementation. Rewritten after each scenario so a crash leaves what was seen. */
struct FRecord
{
	FDateTime Started;
	TArray<FString> Scenarios;
};
static TMap<FString, FRecord> Records;

static FString Header(const FString& Implementation)
{
	const FString Rhi = GDynamicRHI ? FString(GDynamicRHI->GetName()) : FString(TEXT("none"));
	return FString::Printf(TEXT(
		" \"schema\": \"runtimegate.telemetry/1\",\n \"implementation\": \"%s\",\n \"run_id\": \"%s\",\n \"nonce\": \"%s\",\n \"build_id\": \"%s\",\n"
		" \"engine\": {\"name\": \"Unreal Engine\", \"version\": \"%d.%d.%d\", \"full\": \"%s\"},\n"
		" \"environment\": {\"rhi\": \"%s\", \"configuration\": \"%s\", \"platform\": \"%s\", \"mode\": \"play in editor, saved level\", \"editor_usage_data\": %s},\n"
		" \"loaded\": [%s],\n"),
		*Implementation, *Option(TEXT("DoorRun=")), *Option(TEXT("DoorNonce=")), *Option(TEXT("DoorBuildId=")),
		FEngineVersion::Current().GetMajor(), FEngineVersion::Current().GetMinor(), FEngineVersion::Current().GetPatch(), *FEngineVersion::Current().ToString(),
		*Rhi, LexToString(FApp::GetBuildConfiguration()), ANSI_TO_TCHAR(FPlatformProperties::IniPlatformName()), GEngine->AreEditorAnalyticsEnabled() ? TEXT("true") : TEXT("false"), *LoadedFiles());
}

static bool WriteRecord(const FString& Implementation)
{
	const FRecord& Record = Records[Implementation];
	const FString Text = TEXT("{\n") + Header(Implementation) + FString::Printf(TEXT(
		" \"started_at\": \"%s\",\n \"finished_at\": \"%s\",\n"
		" \"units\": {\"t\": \"s\", \"angle\": \"deg\", \"tip_along\": \"m\", \"tip_swing\": \"m\", \"lever\": \"deg\", \"doorway_blocked\": \"bool\", \"state\": \"enum\"},\n"
		" \"states\": [\"closed\", \"opening\", \"open\", \"closing\"],\n"
		" \"sources\": {\"angle\": \"Panel component world X axis in the Frame component's basis\", \"tip\": \"Panel mesh edge point through the component transform\","
		" \"lever\": \"Lever mesh end point about LeverPivot\", \"doorway_blocked\": \"line trace hit on the Panel body\", \"state\": \"reported by the implementation\"},\n"
		" \"scenarios\": [\n%s\n ]\n}\n"),
		*Iso(Record.Started), *Iso(FDateTime::UtcNow()), *FString::Join(Record.Scenarios, TEXT(",\n")));
	return FFileHelper::SaveStringToFile(Text, *(Option(TEXT("DoorOut=")) / FString::Printf(TEXT("telemetry-%s.json"), *Implementation)),
		FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
}

/** Run-length text for channels that rarely change: [[value, count], ...] */
struct FRuns
{
	void Add(const FString& Value)
	{
		if (Count && Value == Last)
		{
			++Count;
			return;
		}
		Flush();
		Last = Value;
		Count = 1;
	}

	void Flush()
	{
		if (Count)
		{
			Text += FString::Printf(TEXT("%s[%s, %d]"), Text.IsEmpty() ? TEXT("") : TEXT(", "), *Last, Count);
		}
		Count = 0;
	}

	FString Text, Last;
	int32 Count = 0;
};

class FRunScenario : public IAutomationLatentCommand
{
public:
	FRunScenario(FAutomationTestBase* InTest, const FString& InImplementation, const FScenario& InScenario)
		: Test(InTest), Implementation(InImplementation), Scenario(InScenario) {}

	virtual ~FRunScenario() override { Release(); }

	virtual bool Update() override
	{
		UWorld* World = GEditor->PlayWorld;
		if (!World || !World->HasBegunPlay())
		{
			return ++Waited > 2000 ? Fail(TEXT("play session did not start")) : false;
		}
		if (!Actor.IsValid())
		{
			if (++Settle < 4)
			{
				return false;
			}
			return Begin(World) ? false : Fail(TEXT("door or one of its parts is missing in the play world"));
		}
		const double Elapsed = World->GetTimeSeconds() - LastTime;
		const double Expected = Scenario.Dt(Tick);
		if (FMath::Abs(Elapsed - Expected) > 1e-5)
		{
			return Fail(FString::Printf(TEXT("tick %d advanced the world by %.7f s, not %.7f s"), Tick, Elapsed, Expected));
		}
		++Tick;
		Sample(World);
		ApplyInputs();
		if (Tick >= Scenario.Ticks)
		{
			return Finish();
		}
		FApp::SetFixedDeltaTime(Scenario.Dt(Tick));
		return false;
	}

private:
	bool Begin(UWorld* World)
	{
		AActor* Found = FindDoor(World, Implementation);
		if (!Found || !Found->Implements<UDoorControl>())
		{
			return false;
		}
		Frame = FindPart<USceneComponent>(Found, TEXT("Frame"));
		Panel = FindPart<UStaticMeshComponent>(Found, TEXT("Panel"));
		LeverPivot = FindPart<USceneComponent>(Found, TEXT("LeverPivot"));
		Lever = FindPart<UStaticMeshComponent>(Found, TEXT("Lever"));
		if (!Frame || !Panel || !LeverPivot || !Lever)
		{
			return false;
		}
		Actor = Found;
		if (!Records.Contains(Implementation))
		{
			Records.Add(Implementation).Started = FDateTime::UtcNow();
		}
		Handle = UDoorLabLibrary::Sink().AddLambda([this](AActor* Source, FName Event, double Time)
		{
			if (Source == Actor.Get())
			{
				Events.Add(FString::Printf(TEXT("[%s, \"%s\"]"), *Num(Time - ZeroTime, 6), *Event.ToString()));
			}
		});
		FApp::SetUseFixedTimeStep(true);
		FApp::SetFixedDeltaTime(Scenario.Dt(0));
		ZeroTime = World->GetTimeSeconds();
		Sample(World);
		ApplyInputs();
		return true;
	}

	void Sample(UWorld* World)
	{
		LastTime = World->GetTimeSeconds();
		const FTransform Basis = Frame->GetComponentTransform();
		const FVector Along = Basis.GetUnitAxis(EAxis::X);
		const FVector Swing = Basis.GetUnitAxis(EAxis::Y);
		const FVector Up = Basis.GetUnitAxis(EAxis::Z);

		const FVector PanelX = Panel->GetComponentTransform().GetUnitAxis(EAxis::X);
		const double Angle = FMath::RadiansToDegrees(FMath::Atan2(PanelX | Swing, PanelX | Along));

		const FVector Edge = Panel->GetComponentTransform().TransformPosition(FVector(50.0, 0.0, 0.0)) - Basis.GetLocation();
		const FVector LeverEnd = Lever->GetComponentTransform().TransformPosition(FVector(0.0, -50.0, 0.0)) - LeverPivot->GetComponentLocation();
		const double LeverAngle = FMath::RadiansToDegrees(FMath::Atan2(LeverEnd | Up, -(LeverEnd | Swing)));

		FHitResult Hit;
		FCollisionQueryParams Params;
		World->LineTraceSingleByChannel(Hit, Basis.TransformPosition(FVector(45.0, -100.0, 100.0)), Basis.TransformPosition(FVector(45.0, 100.0, 100.0)), ECC_Visibility, Params);
		const bool bBlocked = Hit.GetComponent() == Panel;

		const int32 State = ReportedState(Actor.Get());
		const TCHAR* Comma = Count ? TEXT(",") : TEXT("");
		T += Comma + Num(LastTime - ZeroTime, 6);
		A += Comma + Num(Angle, 5);
		X += Comma + Num((Edge | Along) / 100.0, 5);
		Y += Comma + Num((Edge | Swing) / 100.0, 5);
		L.Add(Num(LeverAngle, 3));
		B.Add(bBlocked ? TEXT("true") : TEXT("false"));
		S.Add(FString::FromInt(State));
		++Count;
	}

	void ApplyInputs()
	{
		for (const FInput& Input : Scenario.Inputs)
		{
			if (Input.Tick != Tick)
			{
				continue;
			}
			UObject* Target = Actor.Get();
			if (Input.Action == TEXT("press")) { IDoorControl::Execute_PressSwitch(Target); }
			else if (Input.Action == TEXT("reset")) { IDoorControl::Execute_ResetDoor(Target); }
			else if (Input.Action == TEXT("obstruct")) { IDoorControl::Execute_SetObstruction(Target, true, Input.Value); }
			else { Test->AddError(FString::Printf(TEXT("unknown input %s"), *Input.Action)); }
		}
	}

	bool Finish()
	{
		L.Flush();
		B.Flush();
		S.Flush();
		Records[Implementation].Scenarios.Add(FString::Printf(TEXT(
			"  {\"id\": \"%s\", \"samples\": %d,\n   \"t\": [%s],\n   \"angle\": [%s],\n   \"tip_along\": [%s],\n   \"tip_swing\": [%s],\n   \"lever\": {\"rle\": [%s]},\n"
			"   \"doorway_blocked\": {\"rle\": [%s]},\n   \"state\": {\"rle\": [%s]},\n   \"events\": [%s]}"),
			*Scenario.Id, Count, *T, *A, *X, *Y, *L.Text, *B.Text, *S.Text, *FString::Join(Events, TEXT(", "))));
		Release();
		if (!WriteRecord(Implementation))
		{
			Test->AddError(TEXT("telemetry file could not be written"));
		}
		return true;
	}

	bool Fail(const FString& Reason)
	{
		Test->AddError(FString::Printf(TEXT("%s %s: %s"), *Implementation, *Scenario.Id, *Reason));
		Release();
		return true;
	}

	void Release()
	{
		if (Handle.IsValid())
		{
			UDoorLabLibrary::Sink().Remove(Handle);
			Handle.Reset();
			FApp::SetUseFixedTimeStep(false);
		}
	}

	FAutomationTestBase* Test;
	FString Implementation;
	FScenario Scenario;
	TWeakObjectPtr<AActor> Actor;
	USceneComponent* Frame = nullptr;
	UStaticMeshComponent* Panel = nullptr;
	USceneComponent* LeverPivot = nullptr;
	UStaticMeshComponent* Lever = nullptr;
	FDelegateHandle Handle;
	TArray<FString> Events;
	FString T, A, X, Y;
	FRuns L, B, S;
	double ZeroTime = 0.0;
	double LastTime = 0.0;
	int32 Tick = 0;
	int32 Count = 0;
	int32 Waited = 0;
	int32 Settle = 0;
};

} // namespace DoorContract

IMPLEMENT_COMPLEX_AUTOMATION_TEST(FDoorContractTest, "DoorLab.Contract", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

void FDoorContractTest::GetTests(TArray<FString>& OutBeautifiedNames, TArray<FString>& OutTestCommands) const
{
	const TArray<DoorContract::FScenario> Scenarios = DoorContract::LoadScenarios();
	for (const TCHAR* Implementation : DoorContract::Implementations)
	{
		for (const DoorContract::FScenario& Scenario : Scenarios)
		{
			OutBeautifiedNames.Add(FString::Printf(TEXT("%s.%s"), Implementation, *Scenario.Id));
			OutTestCommands.Add(FString::Printf(TEXT("%s|%s"), Implementation, *Scenario.Id));
		}
	}
}

bool FDoorContractTest::RunTest(const FString& Parameters)
{
	FString Implementation;
	FString ScenarioId;
	Parameters.Split(TEXT("|"), &Implementation, &ScenarioId);
	for (const DoorContract::FScenario& Scenario : DoorContract::LoadScenarios())
	{
		if (Scenario.Id == ScenarioId)
		{
			AutomationOpenMap(DoorContract::LevelPath, true);
			ADD_LATENT_AUTOMATION_COMMAND(DoorContract::FRunScenario(this, Implementation, Scenario));
			ADD_LATENT_AUTOMATION_COMMAND(FEndPlayMapCommand());
			return true;
		}
	}
	AddError(TEXT("scenario is not in the contract"));
	return false;
}

// Asset checks on the saved level, read back by a process that did not create it.
IMPLEMENT_COMPLEX_AUTOMATION_TEST(FDoorAssetTest, "DoorLab.Asset", EAutomationTestFlags::EditorContext | EAutomationTestFlags::ProductFilter)

void FDoorAssetTest::GetTests(TArray<FString>& OutBeautifiedNames, TArray<FString>& OutTestCommands) const
{
	for (const TCHAR* Implementation : DoorContract::Implementations)
	{
		OutBeautifiedNames.Add(Implementation);
		OutTestCommands.Add(Implementation);
	}
}

bool FDoorAssetTest::RunTest(const FString& Implementation)
{
	using namespace DoorContract;

	FAutomationEditorCommonUtils::LoadMap(LevelPath);
	UWorld* World = GEditor->GetEditorWorldContext().World();
	const FString MapFile = FPackageName::LongPackageNameToFilename(LevelPath, FPackageName::GetMapPackageExtension());
	const bool bReopened = World && World->GetOutermost()->GetName() == LevelPath && IFileManager::Get().FileExists(*MapFile);
	AActor* Actor = World ? FindDoor(World, Implementation) : nullptr;
	if (!Actor)
	{
		AddError(TEXT("door is not in the saved level"));
		return false;
	}

	int32 ReloadErrors = 0;
	FString Representation = TEXT("native class ") + Actor->GetClass()->GetName();
	if (UBlueprint* Blueprint = Cast<UBlueprint>(Actor->GetClass()->ClassGeneratedBy))
	{
		FCompilerResultsLog Results;
		FKismetEditorUtilities::CompileBlueprint(Blueprint, EBlueprintCompileOptions::SkipSave, &Results);
		ReloadErrors = Results.NumErrors + Results.NumWarnings + (Blueprint->Status == BS_UpToDate ? 0 : 1);
		Representation = FString::Printf(TEXT("blueprint %s, recompiled after reload: %d errors, %d warnings"), *Blueprint->GetName(), Results.NumErrors, Results.NumWarnings);
		Actor = FindDoor(World, Implementation);
	}

	USceneComponent* Frame = FindPart<USceneComponent>(Actor, TEXT("Frame"));
	USceneComponent* Hinge = FindPart<USceneComponent>(Actor, TEXT("Hinge"));
	UStaticMeshComponent* Panel = FindPart<UStaticMeshComponent>(Actor, TEXT("Panel"));
	USceneComponent* LeverPivot = FindPart<USceneComponent>(Actor, TEXT("LeverPivot"));
	UStaticMeshComponent* Lever = FindPart<UStaticMeshComponent>(Actor, TEXT("Lever"));
	if (!Frame || !Hinge || !Panel || !LeverPivot || !Lever || !Panel->GetStaticMesh())
	{
		AddError(TEXT("a named part or its mesh is missing"));
		return false;
	}
	int32 MissingReferences = 0;
	TInlineComponentArray<UStaticMeshComponent*> Meshes(Actor);
	for (const UStaticMeshComponent* Mesh : Meshes)
	{
		MissingReferences += Mesh->GetStaticMesh() ? 0 : 1;
	}

	const FBox Box = Panel->GetStaticMesh()->GetBoundingBox();
	const FTransform PanelInHinge = Panel->GetComponentTransform().GetRelativeTransform(Hinge->GetComponentTransform());
	const FVector Low = PanelInHinge.TransformPosition(Box.Min);
	const FVector High = PanelInHinge.TransformPosition(Box.Max);
	const FTransform Basis = Frame->GetComponentTransform();
	const FVector PanelX = Panel->GetComponentTransform().GetUnitAxis(EAxis::X);
	const double RestAngle = FMath::RadiansToDegrees(FMath::Atan2(PanelX | Basis.GetUnitAxis(EAxis::Y), PanelX | Basis.GetUnitAxis(EAxis::X)));
	const FVector LeverEnd = Lever->GetComponentTransform().TransformPosition(FVector(0.0, -50.0, 0.0)) - LeverPivot->GetComponentLocation();
	const double RestLever = FMath::RadiansToDegrees(FMath::Atan2(LeverEnd | Basis.GetUnitAxis(EAxis::Z), -(LeverEnd | Basis.GetUnitAxis(EAxis::Y))));
	const bool bSolid = Panel->IsQueryCollisionEnabled() && Panel->GetCollisionResponseToChannel(ECC_Visibility) == ECR_Block;

	const FString Text = TEXT("{\n") + Header(Implementation) + FString::Printf(TEXT(
		" \"started_at\": \"%s\",\n \"finished_at\": \"%s\",\n \"representation\": \"%s\",\n"
		" \"measurements\": {\n"
		"  \"asset.panel_width\": {\"value\": %.6f, \"unit\": \"m\"},\n"
		"  \"asset.panel_height\": {\"value\": %.6f, \"unit\": \"m\"},\n"
		"  \"asset.panel_thickness\": {\"value\": %.6f, \"unit\": \"m\"},\n"
		"  \"asset.hinge_to_near_edge\": {\"value\": %.6f, \"unit\": \"m\"},\n"
		"  \"asset.panel_parent\": {\"value\": \"%s\", \"unit\": \"name\"},\n"
		"  \"asset.hinge_parent\": {\"value\": \"%s\", \"unit\": \"name\"},\n"
		"  \"asset.lever_parent\": {\"value\": \"%s\", \"unit\": \"name\"},\n"
		"  \"asset.rest_angle\": {\"value\": %.6f, \"unit\": \"deg\"},\n"
		"  \"asset.rest_lever\": {\"value\": %.6f, \"unit\": \"deg\"},\n"
		"  \"asset.missing_references\": {\"value\": %d, \"unit\": \"count\"},\n"
		"  \"asset.reload_errors\": {\"value\": %d, \"unit\": \"count\"},\n"
		"  \"asset.panel_solid\": {\"value\": %s, \"unit\": \"bool\"},\n"
		"  \"asset.reopened_from_disk\": {\"value\": %s, \"unit\": \"bool\"}\n }\n}\n"),
		*Iso(FDateTime::UtcNow()), *Iso(FDateTime::UtcNow()), *Representation.ReplaceCharWithEscapedChar(),
		(High.X - Low.X) / 100.0, (High.Z - Low.Z) / 100.0, (High.Y - Low.Y) / 100.0, FMath::Abs(Low.X) / 100.0,
		*Panel->GetAttachParent()->GetName().ToLower(), *Hinge->GetAttachParent()->GetName().ToLower(), *Lever->GetAttachParent()->GetName().ToLower(),
		RestAngle, RestLever, MissingReferences, ReloadErrors, bSolid ? TEXT("true") : TEXT("false"), bReopened ? TEXT("true") : TEXT("false"));
	const FString File = Option(TEXT("DoorOut=")) / FString::Printf(TEXT("asset-%s.json"), *Implementation);
	if (!FFileHelper::SaveStringToFile(Text, *File, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM))
	{
		AddError(TEXT("asset report could not be written"));
	}
	return true;
}
