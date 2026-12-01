#include "DoorGraphBuilder.h"

#include "Components/StaticMeshComponent.h"
#include "DoorControl.h"
#include "EdGraph/EdGraph.h"
#include "EdGraphSchema_K2.h"
#include "Engine/Blueprint.h"
#include "Engine/BlueprintGeneratedClass.h"
#include "Engine/SCS_Node.h"
#include "Engine/SimpleConstructionScript.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Actor.h"
#include "K2Node_CallFunction.h"
#include "K2Node_Event.h"
#include "K2Node_FunctionEntry.h"
#include "K2Node_IfThenElse.h"
#include "K2Node_VariableGet.h"
#include "K2Node_VariableSet.h"
#include "Kismet/GameplayStatics.h"
#include "Kismet/KismetMathLibrary.h"
#include "Kismet2/BlueprintEditorUtils.h"
#include "Kismet2/CompilerResultsLog.h"
#include "Kismet2/KismetEditorUtilities.h"
#include "Misc/PackageName.h"

namespace DoorGraph
{

/** An input: either a link to another node's output pin or a literal typed into the pin. */
struct FArg
{
	UEdGraphPin* Pin = nullptr;
	FString Literal;
	FArg(UEdGraphPin* InPin) : Pin(InPin) {}
	FArg(const TCHAR* InLiteral) : Literal(InLiteral) {}
};

struct FNamedArg
{
	FName Name;
	FArg Value;
};

/** Writes nodes into one graph. Exec is the pin the next impure node is wired to. */
class FWriter
{
public:
	FWriter(UBlueprint* InBlueprint, UEdGraph* InGraph, TArray<FString>& InProblems)
		: Blueprint(InBlueprint), Graph(InGraph), Problems(InProblems) {}

	UEdGraphPin* Exec = nullptr;

	UEdGraphPin* Get(const TCHAR* Variable)
	{
		UK2Node_VariableGet* Node = Place<UK2Node_VariableGet>([&](UK2Node_VariableGet* N) { N->VariableReference.SetSelfMember(Variable); });
		return Pin(Node, Variable);
	}

	void Set(const TCHAR* Variable, const FArg& Value)
	{
		UK2Node_VariableSet* Node = Place<UK2Node_VariableSet>([&](UK2Node_VariableSet* N) { N->VariableReference.SetSelfMember(Variable); });
		Feed(Pin(Node, Variable), Value);
		Chain(Node);
	}

	/** Calls a native function. Pure functions return their value pin; impure ones also join the exec chain. */
	UEdGraphPin* Call(UClass* Class, const TCHAR* Function, std::initializer_list<FNamedArg> Args)
	{
		UFunction* Native = Class->FindFunctionByName(Function);
		if (!Native)
		{
			Problems.Add(FString::Printf(TEXT("no function %s on %s"), Function, *Class->GetName()));
			return nullptr;
		}
		UK2Node_CallFunction* Node = Place<UK2Node_CallFunction>([&](UK2Node_CallFunction* N) { N->SetFromFunction(Native); });
		for (const FNamedArg& Arg : Args)
		{
			Feed(Pin(Node, Arg.Name), Arg.Value);
		}
		if (!Node->IsNodePure())
		{
			Chain(Node);
		}
		return Node->FindPin(UEdGraphSchema_K2::PN_ReturnValue);
	}

	/** Calls a function graph of this Blueprint. */
	void CallSelf(const TCHAR* Function, std::initializer_list<FNamedArg> Args)
	{
		UK2Node_CallFunction* Node = Place<UK2Node_CallFunction>([&](UK2Node_CallFunction* N) { N->FunctionReference.SetSelfMember(Function); });
		for (const FNamedArg& Arg : Args)
		{
			Feed(Pin(Node, Arg.Name), Arg.Value);
		}
		Chain(Node);
	}

	UEdGraphPin* Math(const TCHAR* Function, const FArg& A, const FArg& B)
	{
		return Call(UKismetMathLibrary::StaticClass(), Function, {{TEXT("A"), A}, {TEXT("B"), B}});
	}

	UEdGraphPin* Math(const TCHAR* Function, const FArg& A)
	{
		return Call(UKismetMathLibrary::StaticClass(), Function, {{TEXT("A"), A}});
	}

	void Emit(const TCHAR* Event)
	{
		Call(UDoorLabLibrary::StaticClass(), TEXT("EmitDoorEvent"), {{TEXT("Event"), FArg(Event)}});
	}

	/** Branches on Condition. Both callbacks start with Exec on their own side; the ends are returned. */
	void Branch(UEdGraphPin* Condition, TFunction<void()> Then, TFunction<void()> Else, UEdGraphPin*& OutThenEnd, UEdGraphPin*& OutElseEnd)
	{
		UK2Node_IfThenElse* Node = Place<UK2Node_IfThenElse>([](UK2Node_IfThenElse*) {});
		Feed(Node->GetConditionPin(), FArg(Condition));
		Link(Exec, Node->GetExecPin());
		Exec = Node->GetThenPin();
		Then();
		OutThenEnd = Exec;
		Exec = Node->GetElsePin();
		Else();
		OutElseEnd = Exec;
	}

	void Link(UEdGraphPin* From, UEdGraphPin* To)
	{
		if (!From || !To)
		{
			Problems.Add(FString::Printf(TEXT("%s: link with a missing pin"), *Graph->GetName()));
			return;
		}
		if (!GetDefault<UEdGraphSchema_K2>()->TryCreateConnection(From, To))
		{
			Problems.Add(FString::Printf(TEXT("%s: cannot link %s to %s"), *Graph->GetName(), *From->GetName(), *To->GetName()));
		}
	}

	template <typename TNode>
	TNode* Place(TFunctionRef<void(TNode*)> Setup)
	{
		FGraphNodeCreator<TNode> Creator(*Graph);
		TNode* Node = Creator.CreateNode(false);
		Setup(Node);
		Node->NodePosX = 260 * (Count % 12);
		Node->NodePosY = 180 * (Count / 12);
		++Count;
		Creator.Finalize();
		return Node;
	}

private:
	UEdGraphPin* Pin(UEdGraphNode* Node, FName Name)
	{
		UEdGraphPin* Found = Node->FindPin(Name);
		if (!Found)
		{
			Problems.Add(FString::Printf(TEXT("%s: %s has no pin %s"), *Graph->GetName(), *Node->GetName(), *Name.ToString()));
		}
		return Found;
	}

	void Feed(UEdGraphPin* Target, const FArg& Value)
	{
		if (!Target)
		{
			return;
		}
		if (Value.Pin)
		{
			Link(Value.Pin, Target);
		}
		else
		{
			GetDefault<UEdGraphSchema_K2>()->TrySetDefaultValue(*Target, Value.Literal);
		}
	}

	void Chain(UK2Node* Node)
	{
		if (Exec)
		{
			Link(Exec, Node->GetExecPin());
		}
		Exec = Node->GetThenPin();
	}

	UBlueprint* Blueprint;
	UEdGraph* Graph;
	TArray<FString>& Problems;
	int32 Count = 0;
};

static FEdGraphPinType Type(FName Category, FName SubCategory = NAME_None)
{
	FEdGraphPinType Out;
	Out.PinCategory = Category;
	Out.PinSubCategory = SubCategory;
	return Out;
}

static FEdGraphPinType DoubleType() { return Type(UEdGraphSchema_K2::PC_Real, UEdGraphSchema_K2::PC_Double); }

static UK2Node_FunctionEntry* AddFunction(UBlueprint* Blueprint, const TCHAR* Name, std::initializer_list<TPair<FName, FEdGraphPinType>> Inputs, UEdGraph*& OutGraph)
{
	OutGraph = FBlueprintEditorUtils::CreateNewGraph(Blueprint, Name, UEdGraph::StaticClass(), UEdGraphSchema_K2::StaticClass());
	FBlueprintEditorUtils::AddFunctionGraph<UClass>(Blueprint, OutGraph, true, nullptr);
	TArray<UK2Node_FunctionEntry*> Entries;
	OutGraph->GetNodesOfClass(Entries);
	UK2Node_FunctionEntry* Entry = Entries.Num() ? Entries[0] : nullptr;
	if (Entry)
	{
		for (const TPair<FName, FEdGraphPinType>& Input : Inputs)
		{
			Entry->CreateUserDefinedPin(Input.Key, Input.Value, EGPD_Output);
		}
	}
	return Entry;
}

static void AddComponents(UBlueprint* Blueprint)
{
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	USimpleConstructionScript* Script = Blueprint->SimpleConstructionScript;

	USCS_Node* Frame = Script->CreateNode(USceneComponent::StaticClass(), TEXT("Frame"));
	Script->AddNode(Frame);

	USCS_Node* Hinge = Script->CreateNode(USceneComponent::StaticClass(), TEXT("Hinge"));
	Frame->AddChildNode(Hinge);

	USCS_Node* Panel = Script->CreateNode(UStaticMeshComponent::StaticClass(), TEXT("Panel"));
	UStaticMeshComponent* PanelTemplate = CastChecked<UStaticMeshComponent>(Panel->ComponentTemplate);
	PanelTemplate->SetStaticMesh(Cube);
	PanelTemplate->SetRelativeLocation_Direct(FVector(45.0, 0.0, 100.0));
	PanelTemplate->SetRelativeScale3D_Direct(FVector(0.9, 0.05, 2.0));
	PanelTemplate->SetCollisionProfileName(TEXT("BlockAll"));
	Hinge->AddChildNode(Panel);

	USCS_Node* Pivot = Script->CreateNode(USceneComponent::StaticClass(), TEXT("LeverPivot"));
	USceneComponent* PivotTemplate = CastChecked<USceneComponent>(Pivot->ComponentTemplate);
	PivotTemplate->SetRelativeLocation_Direct(FVector(115.0, -6.0, 110.0));
	PivotTemplate->SetRelativeRotation_Direct(FRotator(0.0, 0.0, -30.0));
	Frame->AddChildNode(Pivot);

	USCS_Node* Lever = Script->CreateNode(UStaticMeshComponent::StaticClass(), TEXT("Lever"));
	UStaticMeshComponent* LeverTemplate = CastChecked<UStaticMeshComponent>(Lever->ComponentTemplate);
	LeverTemplate->SetStaticMesh(Cube);
	LeverTemplate->SetRelativeLocation_Direct(FVector(0.0, -6.0, 0.0));
	LeverTemplate->SetRelativeScale3D_Direct(FVector(0.02, 0.12, 0.02));
	Pivot->AddChildNode(Lever);

	Script->ValidateSceneRootNodes();
}

/** Now = world time in seconds. */
static UEdGraphPin* Now(FWriter& W)
{
	return W.Call(UGameplayStatics::StaticClass(), TEXT("GetTimeSeconds"), {});
}

/** StartP + Direction * (Now - StartTime) / Travel */
static UEdGraphPin* RawProgress(FWriter& W)
{
	UEdGraphPin* Elapsed = W.Math(TEXT("Subtract_DoubleDouble"), Now(W), W.Get(TEXT("StartTime")));
	UEdGraphPin* Fraction = W.Math(TEXT("Divide_DoubleDouble"), Elapsed, W.Get(TEXT("Travel")));
	UEdGraphPin* Sign = W.Call(UKismetMathLibrary::StaticClass(), TEXT("Conv_IntToDouble"), {{TEXT("InInt"), W.Get(TEXT("Direction"))}});
	return W.Math(TEXT("Add_DoubleDouble"), W.Get(TEXT("StartP")), W.Math(TEXT("Multiply_DoubleDouble"), Sign, Fraction));
}

static void Nothing() {}

} // namespace DoorGraph

UBlueprint* BuildDoorBlueprint(const FString& PackageName, const FDoorGraphOptions& Options, TArray<FString>& OutProblems)
{
	using namespace DoorGraph;

	UPackage* Package = CreatePackage(*PackageName);
	const FName AssetName(*FPackageName::GetLongPackageAssetName(PackageName));
	UBlueprint* BP = FKismetEditorUtilities::CreateBlueprint(AActor::StaticClass(), Package, AssetName, BPTYPE_Normal,
		UBlueprint::StaticClass(), UBlueprintGeneratedClass::StaticClass());
	if (!BP)
	{
		OutProblems.Add(TEXT("CreateBlueprint returned null"));
		return nullptr;
	}

	AddComponents(BP);

	auto Variable = [&](const TCHAR* Name, const FEdGraphPinType& PinType, const TCHAR* Default)
	{
		if (!FBlueprintEditorUtils::AddMemberVariable(BP, Name, PinType, Default))
		{
			OutProblems.Add(FString::Printf(TEXT("cannot add variable %s"), Name));
		}
	};
	const FEdGraphPinType Int = Type(UEdGraphSchema_K2::PC_Int);
	const FEdGraphPinType Bool = Type(UEdGraphSchema_K2::PC_Boolean);
	Variable(TEXT("DoorState"), Int, TEXT("0"));
	Variable(TEXT("Direction"), Int, TEXT("0"));
	Variable(TEXT("OpenAngle"), DoubleType(), TEXT("90.0"));
	Variable(TEXT("Travel"), DoubleType(), TEXT("1.2"));
	Variable(TEXT("Debounce"), DoubleType(), TEXT("0.04"));
	Variable(TEXT("P"), DoubleType(), TEXT("0.0"));
	Variable(TEXT("StartP"), DoubleType(), TEXT("0.0"));
	Variable(TEXT("StartTime"), DoubleType(), TEXT("0.0"));
	Variable(TEXT("LastPress"), DoubleType(), TEXT("-1000.0"));
	Variable(TEXT("Obstructed"), Bool, TEXT("false"));
	Variable(TEXT("ObstructionP"), DoubleType(), TEXT("0.0"));

	if (!FBlueprintEditorUtils::ImplementNewInterface(BP, UDoorControl::StaticClass()->GetClassPathName()))
	{
		OutProblems.Add(TEXT("cannot implement DoorControl"));
	}

	UEdGraph* PoseGraph = nullptr;
	UEdGraph* StartGraph = nullptr;
	UEdGraph* AdvanceGraph = nullptr;
	UK2Node_FunctionEntry* PoseEntry = AddFunction(BP, TEXT("ApplyPose"), {}, PoseGraph);
	UK2Node_FunctionEntry* StartEntry = AddFunction(BP, TEXT("StartSegment"),
		{{TEXT("NewDirection"), Int}, {TEXT("FromP"), DoubleType()}, {TEXT("AtTime"), DoubleType()}}, StartGraph);
	UK2Node_FunctionEntry* AdvanceEntry = AddFunction(BP, TEXT("Advance"), {}, AdvanceGraph);
	if (!PoseEntry || !StartEntry || !AdvanceEntry)
	{
		OutProblems.Add(TEXT("function graph without an entry node"));
		return nullptr;
	}

	// Compile the signatures so that variable and function nodes can resolve their members.
	FKismetEditorUtilities::CompileBlueprint(BP);

	UClass* Scene = USceneComponent::StaticClass();
	UClass* KML = UKismetMathLibrary::StaticClass();
	const auto Rotate = [&](FWriter& W, const TCHAR* Component, const FArg& Roll, const FArg& Yaw)
	{
		UEdGraphPin* Rotator = W.Call(KML, TEXT("MakeRotator"), {{TEXT("Roll"), Roll}, {TEXT("Pitch"), FArg(TEXT("0.0"))}, {TEXT("Yaw"), Yaw}});
		W.Call(Scene, TEXT("K2_SetRelativeRotation"), {{UEdGraphSchema_K2::PN_Self, W.Get(Component)}, {TEXT("NewRotation"), Rotator}});
	};

	// ApplyPose: Hinge yaw = OpenAngle * P * P * (3 - 2P)
	{
		FWriter W(BP, PoseGraph, OutProblems);
		W.Exec = PoseEntry->FindPin(UEdGraphSchema_K2::PN_Then);
		UEdGraphPin* Square = W.Math(TEXT("Multiply_DoubleDouble"), W.Get(TEXT("P")), W.Get(TEXT("P")));
		UEdGraphPin* Rest = W.Math(TEXT("Subtract_DoubleDouble"), FArg(TEXT("3.0")), W.Math(TEXT("Multiply_DoubleDouble"), FArg(TEXT("2.0")), W.Get(TEXT("P"))));
		UEdGraphPin* Eased = W.Math(TEXT("Multiply_DoubleDouble"), Square, Rest);
		Rotate(W, TEXT("Hinge"), FArg(TEXT("0.0")), W.Math(TEXT("Multiply_DoubleDouble"), W.Get(TEXT("OpenAngle")), Eased));
	}

	// StartSegment: store the segment, set the state and the lever, report the direction.
	{
		FWriter W(BP, StartGraph, OutProblems);
		W.Exec = StartEntry->FindPin(UEdGraphSchema_K2::PN_Then);
		UEdGraphPin* NewDirection = StartEntry->FindPin(TEXT("NewDirection"));
		W.Set(TEXT("Direction"), NewDirection);
		W.Set(TEXT("StartP"), StartEntry->FindPin(TEXT("FromP")));
		W.Set(TEXT("StartTime"), StartEntry->FindPin(TEXT("AtTime")));
		UEdGraphPin* ThenEnd = nullptr;
		UEdGraphPin* ElseEnd = nullptr;
		W.Branch(W.Math(TEXT("Greater_IntInt"), NewDirection, FArg(TEXT("0"))),
			[&]() { W.Set(TEXT("DoorState"), FArg(TEXT("1"))); Rotate(W, TEXT("LeverPivot"), FArg(TEXT("30.0")), FArg(TEXT("0.0"))); W.Emit(TEXT("opening")); },
			[&]() { W.Set(TEXT("DoorState"), FArg(TEXT("3"))); Rotate(W, TEXT("LeverPivot"), FArg(TEXT("-30.0")), FArg(TEXT("0.0"))); W.Emit(TEXT("closing")); },
			ThenEnd, ElseEnd);
	}

	// Advance
	{
		FWriter W(BP, AdvanceGraph, OutProblems);
		W.Exec = AdvanceEntry->FindPin(UEdGraphSchema_K2::PN_Then);
		UEdGraphPin* Moving = nullptr;
		UEdGraphPin* Idle = nullptr;
		W.Branch(W.Math(TEXT("NotEqual_IntInt"), W.Get(TEXT("Direction")), FArg(TEXT("0"))), &Nothing, &Nothing, Moving, Idle);
		W.Exec = Moving;
		W.Set(TEXT("P"), RawProgress(W));

		TArray<UEdGraphPin*> Incoming;
		if (Options.bReverseWhenBlocked)
		{
			const auto Crossing = [&](const TCHAR* DirectionTest, const TCHAR* StartTest, const TCHAR* EndTest)
			{
				UEdGraphPin* D = W.Math(DirectionTest, W.Get(TEXT("Direction")), FArg(TEXT("0")));
				UEdGraphPin* S = W.Math(StartTest, W.Get(TEXT("StartP")), W.Get(TEXT("ObstructionP")));
				UEdGraphPin* E = W.Math(EndTest, W.Get(TEXT("P")), W.Get(TEXT("ObstructionP")));
				return W.Math(TEXT("BooleanAND"), D, W.Math(TEXT("BooleanAND"), S, E));
			};
			UEdGraphPin* Opening = Crossing(TEXT("Greater_IntInt"), TEXT("Less_DoubleDouble"), TEXT("GreaterEqual_DoubleDouble"));
			UEdGraphPin* Closing = Crossing(TEXT("Less_IntInt"), TEXT("Greater_DoubleDouble"), TEXT("LessEqual_DoubleDouble"));
			UEdGraphPin* Contact = W.Math(TEXT("BooleanAND"), W.Get(TEXT("Obstructed")), W.Math(TEXT("BooleanOR"), Opening, Closing));
			UEdGraphPin* Blocked = nullptr;
			UEdGraphPin* Clear = nullptr;
			W.Branch(Contact,
				[&]()
				{
					W.Emit(TEXT("blocked"));
					UEdGraphPin* Gap = W.Math(TEXT("Abs"), W.Math(TEXT("Subtract_DoubleDouble"), W.Get(TEXT("ObstructionP")), W.Get(TEXT("StartP"))));
					UEdGraphPin* ContactTime = W.Math(TEXT("Add_DoubleDouble"), W.Get(TEXT("StartTime")), W.Math(TEXT("Multiply_DoubleDouble"), Gap, W.Get(TEXT("Travel"))));
					UEdGraphPin* Reverse = W.Math(TEXT("Multiply_IntInt"), W.Get(TEXT("Direction")), FArg(TEXT("-1")));
					W.CallSelf(TEXT("StartSegment"), {{TEXT("NewDirection"), Reverse}, {TEXT("FromP"), W.Get(TEXT("ObstructionP"))}, {TEXT("AtTime"), ContactTime}});
					W.Set(TEXT("P"), RawProgress(W));
				},
				&Nothing, Blocked, Clear);
			Incoming = {Blocked, Clear};
		}
		else
		{
			Incoming = {W.Exec};
		}

		// Both sides of a branch meet again at the first pin of the next node.
		const auto Merge = [&](UEdGraphPin* Target) { for (UEdGraphPin* From : Incoming) { W.Link(From, Target); } };
		const auto EndStop = [&](const TCHAR* DirectionTest, const TCHAR* LimitTest, const TCHAR* Limit, const TCHAR* State, const TCHAR* Event)
		{
			UEdGraphPin* D = W.Math(DirectionTest, W.Get(TEXT("Direction")), FArg(TEXT("0")));
			UEdGraphPin* L = W.Math(LimitTest, W.Get(TEXT("P")), FArg(Limit));
			UEdGraphPin* Reached = W.Math(TEXT("BooleanAND"), D, L);
			UK2Node_IfThenElse* Node = W.Place<UK2Node_IfThenElse>([](UK2Node_IfThenElse*) {});
			W.Link(Reached, Node->GetConditionPin());
			Merge(Node->GetExecPin());
			W.Exec = Node->GetThenPin();
			W.Set(TEXT("P"), FArg(Limit));
			W.Set(TEXT("Direction"), FArg(TEXT("0")));
			W.Set(TEXT("DoorState"), FArg(State));
			W.Emit(Event);
			Incoming = {W.Exec, Node->GetElsePin()};
		};
		EndStop(TEXT("Greater_IntInt"), TEXT("GreaterEqual_DoubleDouble"), TEXT("1.0"), TEXT("2"), TEXT("opened"));
		EndStop(TEXT("Less_IntInt"), TEXT("LessEqual_DoubleDouble"), TEXT("0.0"), TEXT("0"), TEXT("closed"));

		UK2Node_CallFunction* Pose = W.Place<UK2Node_CallFunction>([](UK2Node_CallFunction* N) { N->FunctionReference.SetSelfMember(TEXT("ApplyPose")); });
		Merge(Pose->GetExecPin());
	}

	// Event graph
	{
		UEdGraph* Events = FBlueprintEditorUtils::FindEventGraph(BP);
		for (int32 I = Events->Nodes.Num() - 1; I >= 0; --I)
		{
			FBlueprintEditorUtils::RemoveNode(BP, Events->Nodes[I], true);
		}
		FWriter W(BP, Events, OutProblems);
		const auto Event = [&](const TCHAR* Name, UClass* Owner)
		{
			UK2Node_Event* Node = W.Place<UK2Node_Event>([&](UK2Node_Event* N)
			{
				N->EventReference.SetExternalMember(Name, Owner);
				N->bOverrideFunction = true;
			});
			W.Exec = Node->FindPin(UEdGraphSchema_K2::PN_Then);
			return Node;
		};

		Event(TEXT("ReceiveTick"), AActor::StaticClass());
		W.CallSelf(TEXT("Advance"), {});

		Event(TEXT("PressSwitch"), UDoorControl::StaticClass());
		{
			UEdGraphPin* Since = W.Math(TEXT("Subtract_DoubleDouble"), Now(W), W.Get(TEXT("LastPress")));
			UEdGraphPin* Ignored = nullptr;
			UEdGraphPin* Accepted = nullptr;
			W.Branch(W.Math(TEXT("Less_DoubleDouble"), Since, W.Get(TEXT("Debounce"))), [&]() { W.Emit(TEXT("press_ignored")); }, &Nothing, Ignored, Accepted);
			W.Exec = Accepted;
			W.Set(TEXT("LastPress"), Now(W));
			W.Emit(TEXT("pressed"));
			W.CallSelf(TEXT("Advance"), {});
			UEdGraphPin* AtClosed = W.Math(TEXT("EqualEqual_IntInt"), W.Get(TEXT("DoorState")), FArg(TEXT("0")));
			UEdGraphPin* IsClosing = W.Math(TEXT("EqualEqual_IntInt"), W.Get(TEXT("DoorState")), FArg(TEXT("3")));
			UEdGraphPin* A = nullptr;
			UEdGraphPin* B = nullptr;
			W.Branch(W.Math(TEXT("BooleanOR"), AtClosed, IsClosing),
				[&]() { W.CallSelf(TEXT("StartSegment"), {{TEXT("NewDirection"), FArg(TEXT("1"))}, {TEXT("FromP"), W.Get(TEXT("P"))}, {TEXT("AtTime"), Now(W)}}); },
				[&]() { W.CallSelf(TEXT("StartSegment"), {{TEXT("NewDirection"), FArg(TEXT("-1"))}, {TEXT("FromP"), W.Get(TEXT("P"))}, {TEXT("AtTime"), Now(W)}}); },
				A, B);
		}

		Event(TEXT("ResetDoor"), UDoorControl::StaticClass());
		W.Set(TEXT("Direction"), FArg(TEXT("0")));
		W.Set(TEXT("P"), FArg(TEXT("0.0")));
		W.Set(TEXT("StartP"), FArg(TEXT("0.0")));
		W.Set(TEXT("StartTime"), Now(W));
		W.Set(TEXT("LastPress"), FArg(TEXT("-1000.0")));
		W.Set(TEXT("Obstructed"), FArg(TEXT("false")));
		W.Set(TEXT("DoorState"), FArg(TEXT("0")));
		Rotate(W, TEXT("LeverPivot"), FArg(TEXT("-30.0")), FArg(TEXT("0.0")));
		W.CallSelf(TEXT("ApplyPose"), {});
		W.Emit(TEXT("reset"));

		UK2Node_Event* Obstruct = Event(TEXT("SetObstruction"), UDoorControl::StaticClass());
		W.Set(TEXT("Obstructed"), Obstruct->FindPin(TEXT("bPresent")));
		{
			// ObstructionP = 0.5 - sin(asin(1 - 2y) / 3), with y = angle / OpenAngle
			UEdGraphPin* Y = W.Math(TEXT("Divide_DoubleDouble"), Obstruct->FindPin(TEXT("AngleDeg")), W.Get(TEXT("OpenAngle")));
			UEdGraphPin* Inner = W.Math(TEXT("Subtract_DoubleDouble"), FArg(TEXT("1.0")), W.Math(TEXT("Multiply_DoubleDouble"), FArg(TEXT("2.0")), Y));
			UEdGraphPin* Third = W.Math(TEXT("Divide_DoubleDouble"), W.Math(TEXT("Asin"), Inner), FArg(TEXT("3.0")));
			W.Set(TEXT("ObstructionP"), W.Math(TEXT("Subtract_DoubleDouble"), FArg(TEXT("0.5")), W.Math(TEXT("Sin"), Third)));
		}
	}

	FCompilerResultsLog Results;
	FKismetEditorUtilities::CompileBlueprint(BP, EBlueprintCompileOptions::None, &Results);
	for (const TSharedRef<FTokenizedMessage>& Message : Results.Messages)
	{
		OutProblems.Add(TEXT("compile: ") + Message->ToText().ToString());
	}
	if (BP->Status != BS_UpToDate)
	{
		OutProblems.Add(FString::Printf(TEXT("blueprint status is %d, not up to date"), int32(BP->Status)));
	}
	return OutProblems.Num() ? nullptr : BP;
}

FString DescribeBlueprint(UBlueprint* Blueprint)
{
	TArray<UEdGraph*> Graphs;
	Blueprint->GetAllGraphs(Graphs);
	Graphs.Sort([](const UEdGraph& A, const UEdGraph& B) { return A.GetName() < B.GetName(); });
	FString Out = FString::Printf(TEXT("{\n \"asset\": \"%s\",\n \"parent\": \"%s\",\n \"graphs\": ["), *Blueprint->GetPathName(), *Blueprint->ParentClass->GetName());
	bool bFirstGraph = true;
	for (const UEdGraph* Graph : Graphs)
	{
		TMap<const UEdGraphNode*, int32> Index;
		for (const UEdGraphNode* Node : Graph->Nodes)
		{
			Index.Add(Node, Index.Num());
		}
		FString Nodes;
		FString Links;
		int32 LinkCount = 0;
		for (const UEdGraphNode* Node : Graph->Nodes)
		{
			const FString Title = Node->GetNodeTitle(ENodeTitleType::ListView).ToString().ReplaceCharWithEscapedChar();
			Nodes += FString::Printf(TEXT("%s\n   [%d, \"%s\", \"%s\"]"), Nodes.IsEmpty() ? TEXT("") : TEXT(","), Index[Node], *Node->GetClass()->GetName(), *Title);
			for (const UEdGraphPin* Pin : Node->Pins)
			{
				if (Pin->Direction != EGPD_Output)
				{
					continue;
				}
				for (const UEdGraphPin* To : Pin->LinkedTo)
				{
					++LinkCount;
					Links += FString::Printf(TEXT("%s[%d, \"%s\", %d, \"%s\"]"), Links.IsEmpty() ? TEXT("") : TEXT(", "),
						Index[Node], *Pin->GetName(), Index[To->GetOwningNode()], *To->GetName());
				}
			}
		}
		Out += FString::Printf(TEXT("%s\n  {\"name\": \"%s\", \"node_count\": %d, \"link_count\": %d,\n  \"nodes\": [%s],\n  \"links\": [%s]}"),
			bFirstGraph ? TEXT("") : TEXT(","), *Graph->GetName(), Graph->Nodes.Num(), LinkCount, *Nodes, *Links);
		bFirstGraph = false;
	}
	return Out + TEXT("\n ]\n}\n");
}
