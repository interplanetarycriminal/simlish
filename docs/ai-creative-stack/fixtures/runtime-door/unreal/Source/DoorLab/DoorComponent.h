#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "DoorComponent.generated.h"

class USceneComponent;

/**
 * A hinged door driven by world time.
 *
 * One motion segment is active at a time: it started at SegmentTime with progress SegmentProgress and runs in
 * direction Direction. Progress at any world time is closed form, so nothing accumulates per tick.
 * The panel angle is OpenAngleDeg * (3p^2 - 2p^3).
 */
UCLASS(ClassGroup = (DoorLab), meta = (BlueprintSpawnableComponent))
class DOORLAB_API UDoorComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UDoorComponent();

	UPROPERTY(EditAnywhere, Category = "Door") double OpenAngleDeg = 90.0;
	UPROPERTY(EditAnywhere, Category = "Door") double TravelSeconds = 1.2;
	UPROPERTY(EditAnywhere, Category = "Door") double DebounceSeconds = 0.04;
	UPROPERTY(EditAnywhere, Category = "Door") double LeverDeg = 30.0;

	/** 0 closed, 1 opening, 2 open, 3 closing. */
	UPROPERTY(VisibleInstanceOnly, BlueprintReadOnly, Category = "Door") int32 DoorState = 0;

	void PressSwitch();
	virtual void ResetDoor();
	void SetObstruction(bool bPresent, double AngleDeg);

	virtual void BeginPlay() override;
	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* ThisTickFunction) override;

protected:
	virtual void Emit(FName Event);
	void Advance();
	void StartSegment(int32 NewDirection, double FromProgress, double AtTime);
	void ApplyPose();
	double Now() const;
	double RawProgress(double AtTime) const;
	void SetLever();

	int32 Direction = 0;
	double Progress = 0.0;
	double SegmentProgress = 0.0;
	double SegmentTime = 0.0;
	double LastPressTime = -1000.0;
	bool bObstructed = false;
	double ObstructionProgress = 0.0;

	UPROPERTY() TObjectPtr<USceneComponent> Hinge;
	UPROPERTY() TObjectPtr<USceneComponent> LeverPivot;
};
