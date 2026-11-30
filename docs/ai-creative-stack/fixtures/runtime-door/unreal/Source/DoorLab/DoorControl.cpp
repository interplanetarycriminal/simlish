#include "DoorControl.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"

void UDoorLabLibrary::EmitDoorEvent(AActor* Door, FName Event)
{
	if (Door && Door->GetWorld())
	{
		Sink().Broadcast(Door, Event, Door->GetWorld()->GetTimeSeconds());
	}
}

FDoorEventSink& UDoorLabLibrary::Sink()
{
	static FDoorEventSink Instance;
	return Instance;
}
