#include "DoorActor.h"
#include "Components/StaticMeshComponent.h"
#include "DoorComponent.h"
#include "Engine/StaticMesh.h"
#include "UObject/ConstructorHelpers.h"

ADoorActor::ADoorActor(const FObjectInitializer& Init) : Super(Init)
{
	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cube(TEXT("/Engine/BasicShapes/Cube.Cube"));

	Frame = CreateDefaultSubobject<USceneComponent>(TEXT("Frame"));
	RootComponent = Frame;

	Hinge = CreateDefaultSubobject<USceneComponent>(TEXT("Hinge"));
	Hinge->SetupAttachment(Frame);

	// The engine cube is 100 cm and centered, so the panel spans 0 to 90 cm from the hinge axis and 0 to 200 cm up.
	Panel = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Panel"));
	Panel->SetupAttachment(Hinge);
	Panel->SetStaticMesh(Cube.Object);
	Panel->SetRelativeLocation(FVector(45.0, 0.0, 100.0));
	Panel->SetRelativeScale3D(FVector(0.9, 0.05, 2.0));
	Panel->SetCollisionProfileName(TEXT("BlockAll"));

	LeverPivot = CreateDefaultSubobject<USceneComponent>(TEXT("LeverPivot"));
	LeverPivot->SetupAttachment(Frame);
	LeverPivot->SetRelativeLocation(FVector(115.0, -6.0, 110.0));
	LeverPivot->SetRelativeRotation(FRotator(0.0, 0.0, -30.0));

	Lever = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("Lever"));
	Lever->SetupAttachment(LeverPivot);
	Lever->SetStaticMesh(Cube.Object);
	Lever->SetRelativeLocation(FVector(0.0, -6.0, 0.0));
	Lever->SetRelativeScale3D(FVector(0.02, 0.12, 0.02));

	Door = CreateDefaultSubobject<UDoorComponent>(TEXT("Door"));
}

void ADoorActor::PressSwitch_Implementation()
{
	Door->PressSwitch();
}

void ADoorActor::ResetDoor_Implementation()
{
	Door->ResetDoor();
}

void ADoorActor::SetObstruction_Implementation(bool bPresent, double AngleDeg)
{
	Door->SetObstruction(bPresent, AngleDeg);
}
