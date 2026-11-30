#pragma once

#include "Commandlets/Commandlet.h"
#include "CoreMinimal.h"
#include "DoorLabAssetsCommandlet.generated.h"

/** -run=DoorLabAssets -DoorOut=<dir>: builds BP_Door, BP_DoorNoReverse and the DoorLevel map, saves them and describes the graphs. */
UCLASS()
class UDoorLabAssetsCommandlet : public UCommandlet
{
	GENERATED_BODY()

public:
	UDoorLabAssetsCommandlet();
	virtual int32 Main(const FString& Params) override;
};
