#include "DoorDefects.h"

void UDoorDoubleEventComponent::Emit(FName Event)
{
	static const FName Opening(TEXT("opening"));
	static const FName Opened(TEXT("opened"));
	if (Event == Opening)
	{
		++Listeners;
	}
	const int32 Times = Event == Opened ? FMath::Max(1, Listeners) : 1;
	for (int32 I = 0; I < Times; ++I)
	{
		Super::Emit(Event);
	}
}

void UDoorResetVelocityComponent::ResetDoor()
{
	const int32 MovingDirection = Direction;
	Super::ResetDoor();
	Direction = MovingDirection;
}

ADoorOpen85Actor::ADoorOpen85Actor(const FObjectInitializer& Init)
	: Super(Init.SetDefaultSubobjectClass<UDoorOpen85Component>(TEXT("Door")))
{
}

ADoorDoubleEventActor::ADoorDoubleEventActor(const FObjectInitializer& Init)
	: Super(Init.SetDefaultSubobjectClass<UDoorDoubleEventComponent>(TEXT("Door")))
{
}

ADoorResetVelocityActor::ADoorResetVelocityActor(const FObjectInitializer& Init)
	: Super(Init.SetDefaultSubobjectClass<UDoorResetVelocityComponent>(TEXT("Door")))
{
}
