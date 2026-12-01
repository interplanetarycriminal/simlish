#pragma once

#include "CoreMinimal.h"

class UBlueprint;

struct FDoorGraphOptions
{
	/** False plants a defect: the graph never tests for the obstruction. */
	bool bReverseWhenBlocked = true;
};

/**
 * Creates a door Blueprint whose components, variables, functions and event graph are all built node by node.
 * Returns null and fills OutProblems when a node, pin or link could not be made or the result does not compile cleanly.
 */
UBlueprint* BuildDoorBlueprint(const FString& PackageName, const FDoorGraphOptions& Options, TArray<FString>& OutProblems);

/** Graphs, nodes and links of a Blueprint as JSON text, for review without opening the editor. */
FString DescribeBlueprint(UBlueprint* Blueprint);
