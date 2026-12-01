#include "DoorLabAssetsCommandlet.h"

#include "DoorActor.h"
#include "DoorDefects.h"
#include "DoorGraphBuilder.h"
#include "Engine/Blueprint.h"
#include "Engine/World.h"
#include "Factories/WorldFactory.h"
#include "Misc/FileHelper.h"
#include "Misc/PackageName.h"
#include "Misc/Parse.h"
#include "UObject/Package.h"
#include "UObject/SavePackage.h"

DEFINE_LOG_CATEGORY_STATIC(LogDoorLab, Log, All);

namespace DoorAssets
{

static bool Save(UPackage* Package, UObject* Asset, const FString& Extension)
{
	const FString File = FPackageName::LongPackageNameToFilename(Package->GetName(), Extension);
	Package->MarkPackageDirty();
	FSavePackageArgs Args;
	Args.TopLevelFlags = RF_Public | RF_Standalone;
	const bool bSaved = UPackage::SavePackage(Package, Asset, *File, Args);
	UE_LOG(LogDoorLab, Display, TEXT("DoorLab saved %s: %s"), *Package->GetName(), bSaved ? TEXT("yes") : TEXT("NO"));
	return bSaved;
}

static UBlueprint* MakeBlueprint(const TCHAR* PackageName, const FDoorGraphOptions& Options, const FString& OutDir)
{
	TArray<FString> Problems;
	UBlueprint* Blueprint = BuildDoorBlueprint(PackageName, Options, Problems);
	for (const FString& Problem : Problems)
	{
		UE_LOG(LogDoorLab, Error, TEXT("DoorLab %s: %s"), PackageName, *Problem);
	}
	if (!Blueprint || !Save(Blueprint->GetPackage(), Blueprint, FPackageName::GetAssetPackageExtension()))
	{
		return nullptr;
	}
	if (!OutDir.IsEmpty())
	{
		const FString File = OutDir / FString::Printf(TEXT("graph-%s.json"), *Blueprint->GetName());
		FFileHelper::SaveStringToFile(DescribeBlueprint(Blueprint), *File, FFileHelper::EEncodingOptions::ForceUTF8WithoutBOM);
	}
	return Blueprint;
}

} // namespace DoorAssets

UDoorLabAssetsCommandlet::UDoorLabAssetsCommandlet()
{
	IsClient = false;
	IsServer = false;
	IsEditor = true;
	LogToConsole = true;
}

int32 UDoorLabAssetsCommandlet::Main(const FString& Params)
{
	using namespace DoorAssets;

	FString OutDir;
	FParse::Value(*Params, TEXT("DoorOut="), OutDir);

	FDoorGraphOptions Sound;
	FDoorGraphOptions NoReverse;
	NoReverse.bReverseWhenBlocked = false;
	UBlueprint* Door = MakeBlueprint(TEXT("/Game/BP_Door"), Sound, OutDir);
	UBlueprint* Broken = MakeBlueprint(TEXT("/Game/BP_DoorNoReverse"), NoReverse, OutDir);
	if (!Door || !Broken)
	{
		return 1;
	}

	UPackage* Package = CreatePackage(TEXT("/Game/DoorLevel"));
	UWorldFactory* Factory = NewObject<UWorldFactory>();
	Factory->WorldType = EWorldType::Inactive;
	UWorld* World = Cast<UWorld>(Factory->FactoryCreateNew(UWorld::StaticClass(), Package, TEXT("DoorLevel"), RF_Public | RF_Standalone, nullptr, GWarn));
	if (!World)
	{
		UE_LOG(LogDoorLab, Error, TEXT("DoorLab could not create a world"));
		return 1;
	}

	// Every door stands at a different place and heading, so telemetry must be measured relative to its own frame.
	struct FPlacement { UClass* Class; const TCHAR* Tag; FVector Location; double Yaw; };
	const FPlacement Placements[] = {
		{ADoorActor::StaticClass(), TEXT("unreal-cpp"), FVector(2000, 0, 50), 0.0},
		{Door->GeneratedClass, TEXT("unreal-blueprint"), FVector(2000, 1000, 50), 37.0},
		{ADoorOpen85Actor::StaticClass(), TEXT("unreal-cpp-open85"), FVector(2000, 2000, 50), -110.0},
		{ADoorDoubleEventActor::StaticClass(), TEXT("unreal-cpp-double-event"), FVector(2000, 3000, 50), 90.0},
		{ADoorResetVelocityActor::StaticClass(), TEXT("unreal-cpp-reset-velocity"), FVector(2000, 4000, 50), 15.0},
		{Broken->GeneratedClass, TEXT("unreal-blueprint-no-reverse"), FVector(2000, 5000, 50), 200.0},
	};
	for (const FPlacement& P : Placements)
	{
		AActor* Actor = World->SpawnActor<AActor>(P.Class, FTransform(FRotator(0.0, P.Yaw, 0.0), P.Location));
		if (!Actor)
		{
			UE_LOG(LogDoorLab, Error, TEXT("DoorLab could not place %s"), P.Tag);
			return 1;
		}
		Actor->Tags.Add(P.Tag);
		Actor->SetActorLabel(P.Tag);
	}
	return Save(Package, World, FPackageName::GetMapPackageExtension()) ? 0 : 1;
}
