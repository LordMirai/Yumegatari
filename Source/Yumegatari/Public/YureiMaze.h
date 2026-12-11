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

	int32 WaypointIndex = INDEX_NONE;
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
	virtual void EndPlay(const EEndPlayReason::Type EndPlayReason) override;

public:
	virtual void Tick(float DeltaTime) override;

	// --- Assets ---
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TObjectPtr<UStaticMesh> WallMesh = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TObjectPtr<UStaticMesh> RoofMesh = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TObjectPtr<USoundBase> TurnBellSound = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TSubclassOf<AActor> BellsPickupClass = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TSubclassOf<AActor> LampActorClass = nullptr;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Assets")
	TObjectPtr<USoundBase> WallLowerSound = nullptr;

	// --- Layout & Sizing (UE cm) ---
	// Builds the maze in the editor viewport so you can align doors visually
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	bool bPreviewMazeInEditor = true;

	// Spawns outer perimeter walls with openings at Entrance (West) and Exit (East)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	bool bGeneratePerimeterWalls = true;

	// Number of wall meshes stacked vertically (2 = double-height walls)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout", meta = (ClampMin = "1", ClampMax = "4"))
	int32 WallStackCount = 2;

	// Spawns a roof resting on top of the stacked walls
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	bool bGenerateRoof = true;

	// Extra overhang (cm) beyond the outer perimeter walls on all 4 sides
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout", meta = (ClampMin = "0.0"))
	float RoofOverhang = 0.0f;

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

	// Grid cell for spawning BP_BellsPickup (default: Col 7, Row 0 -- top corner of the exit corridor)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	FIntPoint BellsSpawnCell = FIntPoint(7, 0);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Layout")
	float BellsSpawnZOffset = 50.0f;

	// --- Lamps ---
	// Spawns BP_Lamp around the outside perimeter and flanking the entrance/exit
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Lamps")
	bool bSpawnExteriorLamps = true;

	// Spawns BP_Lamp tucked into interior corners to illuminate the roofed corridors
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Lamps")
	bool bSpawnInteriorLamps = true;

	// Distance (cm) outside the outer perimeter walls where exterior lamps stand
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Lamps", meta = (ClampMin = "20.0"))
	float ExteriorLampOffset = 100.0f;

	// Cell spacing along the North/South exterior walls (2 = every 2 cells)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Lamps", meta = (ClampMin = "1", ClampMax = "4"))
	int32 ExteriorLampCellSpacing = 2;

	// Inset (cm) from cell walls for interior corner lamps so corridors stay unobstructed
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Lamps", meta = (ClampMin = "30.0"))
	float InteriorLampCornerOffset = 65.0f;

	// Controls interior lamp density (higher = fewer lamps)
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Lamps", meta = (ClampMin = "1", ClampMax = "6"))
	int32 InteriorLampCellInterval = 3;

	// --- Movement & Triggers ---
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Movement", meta = (ClampMin = "10.0"))
	float WallMoveSpeed = 250.0f;

	// Speed (cm/s) at which the single guide bell zips to the next corner
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Movement", meta = (ClampMin = "100.0"))
	float BellMoveSpeed = 1800.0f;

	// Fraction of CellSize used as the radius for each corner's bell & path-reveal trigger
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "YureiMaze|Movement", meta = (ClampMin = "0.2", ClampMax = "1.5"))
	float TurnTriggerRadiusScale = 0.55f;

	// --- Anchors ---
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
	bool bPendingBellPlayAtWaypoint = false;

	FVector ComputedWallScale = FVector::OneVector;
	float BaseMeshYawOffset = 0.0f;
	FVector MeshBottomCenterOffset = FVector::ZeroVector;
	float RaisedZ = 0.0f;

	UPROPERTY(Transient)
	TArray<TObjectPtr<UStaticMeshComponent>> StaticWalls;

	UPROPERTY(Transient)
	TArray<FMovingWallEntry> PathRevealWalls;

	UPROPERTY(Transient)
	TArray<TObjectPtr<USphereComponent>> TurnTriggers;

	UPROPERTY(Transient)
	TMap<TObjectPtr<USphereComponent>, FTurnRevealNode> TriggerToRevealMap;

	UPROPERTY(Transient)
	TObjectPtr<UAudioComponent> GuideBellAudio = nullptr;

	TArray<FVector> GuideWaypoints;
	int32 CurrentGuideWaypointIndex = 0;

	UPROPERTY(Transient)
	TObjectPtr<AActor> SpawnedBellsActor = nullptr;

	UPROPERTY(Transient)
	TArray<TObjectPtr<AActor>> SpawnedLampActors;

	FMovingWallEntry NoReturnEntry;
	FMovingWallEntry ExitBlockingEntry;

	void ClearGeneratedMaze();
	void ResolveWallDimensions();
	void AttachUpperWallTiers(UStaticMeshComponent* BaseWallComp);
	void SpawnRoof();
	void SpawnBellsPickup();
	void SpawnLamps(const TArray<FString>& AsciiGrid);
	AActor* SpawnSingleLamp(const FVector& LocalLoc, float LocalYaw);
	void BuildMazeFromPreset(int32 Index, bool bIsRuntime);
	UStaticMeshComponent* SpawnWallComponent(const TCHAR* BaseName, const FVector& RelativeLoc, const FRotator& RelativeRot);
	void BuildSolutionTurnsAndRevealWalls(const TArray<FString>& AsciiGrid, const FIntPoint& StartCell, const FIntPoint& GoalCell, bool bIsRuntime);
	bool UpdateWallEntry(FMovingWallEntry& Entry, float DeltaTime);
	float GetTotalWallHeight() const { return WallHeight * FMath::Max(1, WallStackCount); }
	float GetSunkZ() const { return RaisedZ - (GetTotalWallHeight() + SinkExtraDepth); }

	UFUNCTION()
	void OnTurnTriggerOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor,
		UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult);
};