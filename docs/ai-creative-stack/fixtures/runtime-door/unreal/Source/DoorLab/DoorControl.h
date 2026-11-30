#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "UObject/Interface.h"
#include "DoorControl.generated.h"

/** What every door implementation must accept, whether it is C++ or Blueprint. */
UINTERFACE(BlueprintType)
class DOORLAB_API UDoorControl : public UInterface
{
	GENERATED_BODY()
};

class DOORLAB_API IDoorControl
{
	GENERATED_BODY()

public:
	UFUNCTION(BlueprintCallable, BlueprintNativeEvent, Category = "Door")
	void PressSwitch();

	UFUNCTION(BlueprintCallable, BlueprintNativeEvent, Category = "Door")
	void ResetDoor();

	/** An obstacle the panel cannot pass, given as an angle in degrees from closed. */
	UFUNCTION(BlueprintCallable, BlueprintNativeEvent, Category = "Door")
	void SetObstruction(bool bPresent, double AngleDeg);
};

/** Native sink for door events: the actor, the event name and the world time of emission in seconds. */
DECLARE_MULTICAST_DELEGATE_ThreeParams(FDoorEventSink, AActor*, FName, double);

UCLASS()
class DOORLAB_API UDoorLabLibrary : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Reports a door event. Both the C++ component and the Blueprint graph call this one function. */
	UFUNCTION(BlueprintCallable, Category = "Door", meta = (DefaultToSelf = "Door"))
	static void EmitDoorEvent(AActor* Door, FName Event);

	static FDoorEventSink& Sink();
};
