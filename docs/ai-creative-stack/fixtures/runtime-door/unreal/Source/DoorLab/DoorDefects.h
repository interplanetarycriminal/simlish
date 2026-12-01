#pragma once

#include "CoreMinimal.h"
#include "DoorActor.h"
#include "DoorComponent.h"
#include "DoorDefects.generated.h"

/** Planted defect: the panel stops 5 degrees short. Every state and every event is still correct. */
UCLASS()
class DOORLAB_API UDoorOpen85Component : public UDoorComponent
{
	GENERATED_BODY()

public:
	UDoorOpen85Component() { OpenAngleDeg = 85.0; }
};

/** Planted defect: each reopening leaves one more listener behind, so "opened" is reported more than once. */
UCLASS()
class DOORLAB_API UDoorDoubleEventComponent : public UDoorComponent
{
	GENERATED_BODY()

protected:
	virtual void Emit(FName Event) override;

	int32 Listeners = 0;
};

/** Planted defect: reset puts the panel back but leaves it moving. */
UCLASS()
class DOORLAB_API UDoorResetVelocityComponent : public UDoorComponent
{
	GENERATED_BODY()

public:
	virtual void ResetDoor() override;
};

UCLASS()
class DOORLAB_API ADoorOpen85Actor : public ADoorActor
{
	GENERATED_BODY()

public:
	ADoorOpen85Actor(const FObjectInitializer& Init);
};

UCLASS()
class DOORLAB_API ADoorDoubleEventActor : public ADoorActor
{
	GENERATED_BODY()

public:
	ADoorDoubleEventActor(const FObjectInitializer& Init);
};

UCLASS()
class DOORLAB_API ADoorResetVelocityActor : public ADoorActor
{
	GENERATED_BODY()

public:
	ADoorResetVelocityActor(const FObjectInitializer& Init);
};
