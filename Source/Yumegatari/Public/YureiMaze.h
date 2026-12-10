// Fill out your copyright notice in the Description page of Project Settings.

#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "YureiMaze.generated.h"

class UStaticMeshComponent;
class UAudioComponent;
class USphereComponent;
class UStaticMesh;
class USoundBase;

USTRUCT()
struct FMovingWallEntry
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UStaticMeshComponent> MeshComp = nullptr;

	float CurrentZ = 0.0f;
	float TargetZ = 0.0f;
};

USTRUCT()
struct FTurnRevealNode
{
	GENERATED_BODY()

	UPROPERTY()
	TObjectPtr<UAudioComponent> BellAudio = nullptr;

	int32 RevealWallIndex = INDEX_NONE;
	bool bRevealed = false;
};

UCLASS()
class YUMEGATARI_API AYureiMaze : public AActor
{
	GENERATED_BODY()

public:
	AYureiMaze();

protected:
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;

public:
	virtual void Tick(float DeltaTime) override;

	// --- Assets ---
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TObjectPtr<UStaticMesh> WallMesh = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TObjectPtr<USoundBase> TurnBellSound = nullptr;

	// --- Layout & Sizing (UE cm) ---
	// Builds the maze in the editor viewport so you can align doors and anchors visually
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	bool bPreviewMazeInEditor = true;

	// Spawns outer perimeter walls with openings at Entrance (West) and Goal (East)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	bool bGeneratePerimeterWalls = true;

	// If true, CellSize and WallHeight are derived directly from WallMesh bounds.
	// If false, walls are scaled to match your manual CellSize and WallHeight.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	bool bAutoSizeFromWallMesh = true;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout", meta = (ClampMin = "50.0", EditCondition = "!bAutoSizeFromWallMesh"))
	float CellSize = 400.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout", meta = (ClampMin = "50.0", EditCondition = "!bAutoSizeFromWallMesh"))
	float WallHeight = 300.0f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout", meta = (ClampMin = "0.0"))
	float SinkExtraDepth = 20.0f;

	// If true, picks one of the 3 curated presets randomly on BeginPlay
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	bool bPickRandomPreset = true;

	// Used for editor preview and when bPickRandomPreset is false (0, 1, or 2)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout", meta = (ClampMin = "0", ClampMax = "2"))
	int32 PresetIndex = 0;

	// --- Movement & Triggers ---
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Movement", meta = (ClampMin = "10.0"))
	float WallMoveSpeed = 250.0f;

	// Fraction of CellSize used as the radius for each corner's bell & path-reveal trigger
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Movement", meta = (ClampMin = "0.2", ClampMax = "1.5"))
	float TurnTriggerRadiusScale = 0.55f;

	// --- Anchors (Drag these in BP_YureiMaze Viewport to align with your exit/goal gap) ---
	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "YureiMaze|Components")
	TObjectPtr<USceneComponent> MazeRoot = nullptr;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "YureiMaze|Components")
	TObjectPtr<USceneComponent> NoReturnWallAnchor = nullptr;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "YureiMaze|Components")
	TObjectPtr<USceneComponent> ExitBlockingWallAnchor = nullptr;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "YureiMaze|Components")
	TObjectPtr<UStaticMeshComponent> NoReturnWallMesh = nullptr;

	UPROPERTY(VisibleAnywhere, BlueprintReadOnly, Category = "YureiMaze|Components")
	TObjectPtr<UStaticMeshComponent> ExitBlockingWallMesh = nullptr;

	// --- Callable Events (Fired by BP_BellsPickup) ---
	UFUNCTION(BlueprintCallable, Category = "YureiMaze|Events")
	void OnBellObtained();

	UFUNCTION(BlueprintCallable, Category = "YureiMaze|Events")
	void RaiseNoReturnWall();

	UFUNCTION(BlueprintCallable, Category = "YureiMaze|Events")
	void LowerExitWall();

	UFUNCTION(BlueprintCallable, Category = "YureiMaze|Events")
	void SilenceMazeBells();

private:
	static constexpr int32 GridCols = 8;
	static constexpr int32 GridRows = 4;

	bool bGoalReached = false;

	FVector ComputedWallScale = FVector::OneVector;
	float BaseMeshYawOffset = 0.0f;
	FVector MeshBottomCenterOffset = FVector::ZeroVector;
	float RaisedZ = 0.0f;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> StaticWalls;

	UPROPERTY(Transient)
	TArray<FMovingWallEntry> PathRevealWalls;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UAudioComponent>> TurnAudioComponents;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USphereComponent>> TurnTriggers;

	UPROPERTY(Transient)
	TMap<TObjectPtr<USphereComponent>, FTurnRevealNode> TriggerToRevealMap;

	FMovingWallEntry NoReturnEntry;
	FMovingWallEntry ExitBlockingEntry;

	void ClearGeneratedMaze();
	void ResolveWallDimensions();
	void BuildMazeFromPreset(int32 Index, bool bIsRuntime);
	UStaticMeshComponent* SpawnWallComponent(const TCHAR* BaseName, const FVector& RelativeLoc, const FRotator& RelativeRot);
	void BuildSolutionTurnsAndRevealWalls(const TArray<FString>& AsciiGrid, const FIntPoint& StartCell, const FIntPoint& GoalCell, bool bIsRuntime);
	bool UpdateWallEntry(FMovingWallEntry& Entry, float DeltaTime);
	float GetSunkZ() const { return RaisedZ - (WallHeight + SinkExtraDepth); }

	UFUNCTION()
	void OnTurnTriggerOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor,
		UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
};