#include "DoorComponent.h"
#include "Components/SceneComponent.h"
#include "DoorControl.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"

namespace DoorMath
{
	static double Ease(double P) { return P * P * (3.0 - 2.0 * P); }

	/** Exact inverse of Ease on [0, 1]. */
	static double InverseEase(double Y)
	{
		return 0.5 - FMath::Sin(FMath::Asin(FMath::Clamp(1.0 - 2.0 * Y, -1.0, 1.0)) / 3.0);
	}

	static USceneComponent* FindScene(const AActor* Owner, const TCHAR* Name)
	{
		TInlineComponentArray<USceneComponent*> Found(Owner);
		for (USceneComponent* C : Found)
		{
			if (C->GetFName() == FName(Name))
			{
				return C;
			}
		}
		return nullptr;
	}
}

UDoorComponent::UDoorComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
}

void UDoorComponent::BeginPlay()
{
	Super::BeginPlay();
	Hinge = DoorMath::FindScene(GetOwner(), TEXT("Hinge"));
	LeverPivot = DoorMath::FindScene(GetOwner(), TEXT("LeverPivot"));
	SetLever();
}

void UDoorComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction)
{
	Super::TickComponent(DeltaTime, TickType, ThisTickFunction);
	Advance();
}

double UDoorComponent::Now() const
{
	return GetWorld()->GetTimeSeconds();
}

double UDoorComponent::RawProgress(double AtTime) const
{
	return SegmentProgress + Direction * (AtTime - SegmentTime) / TravelSeconds;
}

void UDoorComponent::Emit(FName Event)
{
	UDoorLabLibrary::EmitDoorEvent(GetOwner(), Event);
}

void UDoorComponent::SetLever()
{
	if (LeverPivot)
	{
		const bool bTargetOpen = DoorState == 1 || DoorState == 2;
		LeverPivot->SetRelativeRotation(FRotator(0.0, 0.0, bTargetOpen ? LeverDeg : -LeverDeg));
	}
}

void UDoorComponent::ApplyPose()
{
	if (Hinge)
	{
		Hinge->SetRelativeRotation(FRotator(0.0, OpenAngleDeg * DoorMath::Ease(Progress), 0.0));
	}
}

void UDoorComponent::StartSegment(int32 NewDirection, double FromProgress, double AtTime)
{
	Direction = NewDirection;
	SegmentProgress = FromProgress;
	SegmentTime = AtTime;
	DoorState = NewDirection > 0 ? 1 : 3;
	SetLever();
	Emit(NewDirection > 0 ? TEXT("opening") : TEXT("closing"));
}

void UDoorComponent::Advance()
{
	if (Direction == 0)
	{
		return;
	}
	const double T = Now();
	Progress = RawProgress(T);

	const bool bHitOpening = Direction > 0 && SegmentProgress < ObstructionProgress && Progress >= ObstructionProgress;
	const bool bHitClosing = Direction < 0 && SegmentProgress > ObstructionProgress && Progress <= ObstructionProgress;
	if (bObstructed && (bHitOpening || bHitClosing))
	{
		// The reversal happens at the exact contact time, which may fall between two ticks.
		const double Contact = SegmentTime + FMath::Abs(ObstructionProgress - SegmentProgress) * TravelSeconds;
		Emit(TEXT("blocked"));
		StartSegment(-Direction, ObstructionProgress, Contact);
		Progress = RawProgress(T);
	}
	if (Direction > 0 && Progress >= 1.0)
	{
		Progress = 1.0;
		Direction = 0;
		DoorState = 2;
		Emit(TEXT("opened"));
	}
	else if (Direction < 0 && Progress <= 0.0)
	{
		Progress = 0.0;
		Direction = 0;
		DoorState = 0;
		Emit(TEXT("closed"));
	}
	ApplyPose();
}

void UDoorComponent::PressSwitch()
{
	const double T = Now();
	if (T - LastPressTime < DebounceSeconds)
	{
		Emit(TEXT("press_ignored"));
		return;
	}
	LastPressTime = T;
	Emit(TEXT("pressed"));
	Advance();
	const bool bGoOpen = DoorState == 0 || DoorState == 3;
	StartSegment(bGoOpen ? 1 : -1, Progress, T);
}

void UDoorComponent::ResetDoor()
{
	Direction = 0;
	Progress = 0.0;
	SegmentProgress = 0.0;
	SegmentTime = Now();
	LastPressTime = -1000.0;
	bObstructed = false;
	DoorState = 0;
	SetLever();
	ApplyPose();
	Emit(TEXT("reset"));
}

void UDoorComponent::SetObstruction(bool bPresent, double AngleDeg)
{
	bObstructed = bPresent;
	ObstructionProgress = DoorMath::InverseEase(AngleDeg / OpenAngleDeg);
}
