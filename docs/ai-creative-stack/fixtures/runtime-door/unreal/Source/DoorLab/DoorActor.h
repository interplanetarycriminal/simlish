#pragma once

#include "CoreMinimal.h"
#include "DoorControl.h"
#include "GameFramework/Actor.h"
#include "DoorActor.generated.h"

class UDoorComponent;
class USceneComponent;
class UStaticMeshComponent;

/** The C++ door: a 0.9 m by 2.0 m panel on a hinge, with a lever switch beside the opening. */
UCLASS()
class DOORLAB_API ADoorActor : public AActor, public IDoorControl
{
	GENERATED_BODY()

public:
	ADoorActor(const FObjectInitializer& Init);

	virtual void PressSwitch_Implementation() override;
	virtual void ResetDoor_Implementation() override;
	virtual void SetObstruction_Implementation(bool bPresent, double AngleDeg) override;

protected:
	UPROPERTY(VisibleAnywhere, Category = "Door") TObjectPtr<USceneComponent> Frame;
	UPROPERTY(VisibleAnywhere, Category = "Door") TObjectPtr<USceneComponent> Hinge;
	UPROPERTY(VisibleAnywhere, Category = "Door") TObjectPtr<UStaticMeshComponent> Panel;
	UPROPERTY(VisibleAnywhere, Category = "Door") TObjectPtr<USceneComponent> LeverPivot;
	UPROPERTY(VisibleAnywhere, Category = "Door") TObjectPtr<UStaticMeshComponent> Lever;
	UPROPERTY(VisibleAnywhere, Category = "Door") TObjectPtr<UDoorComponent> Door;
};
