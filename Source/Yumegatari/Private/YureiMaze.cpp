// Fill out your copyright notice in the Description page of Project Settings.

#include "YureiMaze.h"
#include "Algo/Reverse.h"
#include "Components/AudioComponent.h"
#include "Components/SphereComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Containers/Queue.h"
#include "Engine/StaticMesh.h"
#include "GameFramework/Pawn.h"
#include "Kismet/GameplayStatics.h"
#include "Sound/SoundBase.h"

namespace
{
	// Columns 0..6 are the 7x4 maze; Column 7 is the 1x4 GOAL-to-EXIT corridor
	constexpr int32 MazeCols = 7;
	constexpr int32 MazeRows = 4;

	const TArray<TArray<FString>>& GetMazePresets()
	{
		// 3 verified 7x4 solvable maze presets (15 chars wide x 9 rows tall).
		// StartCell = (0, 1) [West EntranceShoji], GoalCell = (6, 1) [NoReturnWall gap into Corridor]
		static const TArray<TArray<FString>> Presets = {
			// Preset 0: Winding S-curves
			{
				TEXT("+-+-+-+-+-+-+-+"),
				TEXT("|   |     |   |"),
				TEXT("+ + + +-+ + + +"),
				TEXT("| | | |   | | |"),
				TEXT("+-+ + + +-+ + +"),
				TEXT("|   | |   | | |"),
				TEXT("+ +-+ +-+ + +-+"),
				TEXT("|     |       |"),
				TEXT("+-+-+-+-+-+-+-+")
			},
			// Preset 1: Deep lower sweep then zig-zag back up
			{
				TEXT("+-+-+-+-+-+-+-+"),
				TEXT("| |     |     |"),
				TEXT("+ + +-+ +-+-+ +"),
				TEXT("| | |   |   | |"),
				TEXT("+ + + +-+ + + +"),
				TEXT("| | | |   | | |"),
				TEXT("+ + + +-+ + + +"),
				TEXT("|   |     |   |"),
				TEXT("+-+-+-+-+-+-+-+")
			},
			// Preset 2: Tight vertical switchbacks across the room
			{
				TEXT("+-+-+-+-+-+-+-+"),
				TEXT("|     |   |   |"),
				TEXT("+-+-+ + + + + +"),
				TEXT("|   | | | | | |"),
				TEXT("+ + + + + + +-+"),
				TEXT("| | | | | |   |"),
				TEXT("+ + +-+ + +-+ +"),
				TEXT("| |     |     |"),
				TEXT("+-+-+-+-+-+-+-+")
			}
		};
		return Presets;
	}
}

AYureiMaze::AYureiMaze()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.bStartWithTickEnabled = false;

	MazeRoot = CreateDefaultSubobject<USceneComponent>(TEXT("MazeRoot"));
	MazeRoot->SetMobility(EComponentMobility::Movable);
	SetRootComponent(MazeRoot);

	NoReturnWallAnchor = CreateDefaultSubobject<USceneComponent>(TEXT("NoReturnWallAnchor"));
	NoReturnWallAnchor->SetMobility(EComponentMobility::Movable);
	NoReturnWallAnchor->SetupAttachment(MazeRoot);

	NoReturnWallMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("NoReturnWallMesh"));
	NoReturnWallMesh->SetMobility(EComponentMobility::Movable);
	NoReturnWallMesh->SetupAttachment(NoReturnWallAnchor);

	ExitBlockingWallAnchor = CreateDefaultSubobject<USceneComponent>(TEXT("ExitBlockingWallAnchor"));
	ExitBlockingWallAnchor->SetMobility(EComponentMobility::Movable);
	ExitBlockingWallAnchor->SetupAttachment(MazeRoot);

	ExitBlockingWallMesh = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("ExitBlockingWallMesh"));
	ExitBlockingWallMesh->SetMobility(EComponentMobility::Movable);
	ExitBlockingWallMesh->SetupAttachment(ExitBlockingWallAnchor);
}

void AYureiMaze::ClearGeneratedMaze()
{
	TArray<UActorComponent*> AllComps;
	GetComponents(AllComps);
	for (UActorComponent* Comp : AllComps)
	{
		if (Comp && Comp->ComponentHasTag(TEXT("YureiMazeGenerated")))
		{
			Comp->DestroyComponent();
		}
	}

	for (AActor* Lamp : SpawnedLampActors)
	{
		if (IsValid(Lamp))
		{
			Lamp->Destroy();
		}
	}
	SpawnedLampActors.Empty();

	if (IsValid(SpawnedBellsActor))
	{
		SpawnedBellsActor->Destroy();
	}
	SpawnedBellsActor = nullptr;

	StaticWalls.Empty();
	PathRevealWalls.Empty();
	TurnTriggers.Empty();
	TriggerToRevealMap.Empty();

	bPendingBellPlayAtWaypoint = false;
	GuideBellAudio = nullptr;
	GuideWaypoints.Empty();
	CurrentGuideWaypointIndex = 0;
}

void AYureiMaze::EndPlay(const EEndPlayReason::Type EndPlayReason)
{
	ClearGeneratedMaze();
	Super::EndPlay(EndPlayReason);
}

void AYureiMaze::AttachUpperWallTiers(UStaticMeshComponent* BaseWallComp)
{
	const int32 StackCount = FMath::Max(1, WallStackCount);
	if (!BaseWallComp || StackCount <= 1)
	{
		return;
	}

	const float UnscaledTierHeight = (ComputedWallScale.Z > KINDA_SMALL_NUMBER)
		? (WallHeight / ComputedWallScale.Z)
		: WallHeight;

	for (int32 Tier = 1; Tier < StackCount; ++Tier)
	{
		const FName TierName = MakeUniqueObjectName(this, UStaticMeshComponent::StaticClass(), TEXT("WallUpperTier"));
		UStaticMeshComponent* TierComp = NewObject<UStaticMeshComponent>(this, TierName);
		if (!TierComp)
		{
			continue;
		}

		TierComp->ComponentTags.Add(TEXT("YureiMazeGenerated"));
		TierComp->SetMobility(EComponentMobility::Movable);
		TierComp->SetupAttachment(BaseWallComp);
		TierComp->SetRelativeLocationAndRotation(FVector(0.0f, 0.0f, UnscaledTierHeight * Tier), FRotator::ZeroRotator);
		TierComp->SetRelativeScale3D(FVector::OneVector);
		if (WallMesh)
		{
			TierComp->SetStaticMesh(WallMesh);
		}
		TierComp->RegisterComponent();
	}
}

void AYureiMaze::SpawnRoof()
{
	if (!bGenerateRoof)
	{
		return;
	}

	UStaticMesh* ActiveRoofMesh = RoofMesh;
	bool bUsingFallbackCube = false;
	if (!ActiveRoofMesh)
	{
		ActiveRoofMesh = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
		bUsingFallbackCube = (ActiveRoofMesh != nullptr);
	}

	if (!ActiveRoofMesh)
	{
		return;
	}

	const FName RoofName = MakeUniqueObjectName(this, UStaticMeshComponent::StaticClass(), TEXT("MazeRoof"));
	UStaticMeshComponent* RoofComp = NewObject<UStaticMeshComponent>(this, RoofName);
	if (!RoofComp)
	{
		return;
	}

	const FBox Bounds = ActiveRoofMesh->GetBoundingBox();
	const FVector BoundsSize = Bounds.GetSize();

	const float TargetWidth = (GridCols * CellSize) + (RoofOverhang * 2.0f);
	const float TargetDepth = (GridRows * CellSize) + (RoofOverhang * 2.0f);

	const float ScaleX = (BoundsSize.X > KINDA_SMALL_NUMBER) ? (TargetWidth / BoundsSize.X) : 1.0f;
	const float ScaleY = (BoundsSize.Y > KINDA_SMALL_NUMBER) ? (TargetDepth / BoundsSize.Y) : 1.0f;
	const float ScaleZ = bUsingFallbackCube ? 0.2f : 1.0f;

	const float CenterX = (GridCols * CellSize) * 0.5f;
	const float CenterY = (GridRows * CellSize) * 0.5f;
	const float RoofBaseZ = GetTotalWallHeight();

	const FVector RoofLoc(
		CenterX - (Bounds.GetCenter().X * ScaleX),
		CenterY - (Bounds.GetCenter().Y * ScaleY),
		RoofBaseZ - (Bounds.Min.Z * ScaleZ)
	);

	RoofComp->ComponentTags.Add(TEXT("YureiMazeGenerated"));
	RoofComp->SetMobility(EComponentMobility::Movable);
	RoofComp->SetupAttachment(MazeRoot);
	RoofComp->SetRelativeLocationAndRotation(RoofLoc, FRotator::ZeroRotator);
	RoofComp->SetRelativeScale3D(FVector(ScaleX, ScaleY, ScaleZ));
	RoofComp->SetStaticMesh(ActiveRoofMesh);
	RoofComp->RegisterComponent();
}

void AYureiMaze::OnConstruction(const FTransform& Transform)
{
	Super::OnConstruction(Transform);

	ClearGeneratedMaze();
	ResolveWallDimensions();

	const FVector LocalXYOffset(
		-(MeshBottomCenterOffset.X * ComputedWallScale.X),
		-(MeshBottomCenterOffset.Y * ComputedWallScale.Y),
		RaisedZ
	);

	// Auto-position NoReturnWall in the Row 1 gap between Maze (Col 6) and Corridor (Col 7)
	if (NoReturnWallAnchor)
	{
		NoReturnWallAnchor->SetRelativeLocationAndRotation(
			FVector(MazeCols * CellSize, 1.5f * CellSize, 0.0f),
			FRotator(0.0f, 90.0f + BaseMeshYawOffset, 0.0f)
		);
	}
	if (NoReturnWallMesh)
	{
		if (WallMesh)
		{
			NoReturnWallMesh->SetStaticMesh(WallMesh);
		}
		NoReturnWallMesh->SetRelativeScale3D(ComputedWallScale);
		NoReturnWallMesh->SetRelativeLocation(LocalXYOffset);
		AttachUpperWallTiers(NoReturnWallMesh);
	}

	// Auto-position ExitBlockingWall horizontally across the Corridor between Row 1 and Row 2
	if (ExitBlockingWallAnchor)
	{
		ExitBlockingWallAnchor->SetRelativeLocationAndRotation(
			FVector((MazeCols + 0.5f) * CellSize, 2.0f * CellSize, 0.0f),
			FRotator(0.0f, BaseMeshYawOffset, 0.0f)
		);
	}
	if (ExitBlockingWallMesh)
	{
		if (WallMesh)
		{
			ExitBlockingWallMesh->SetStaticMesh(WallMesh);
		}
		ExitBlockingWallMesh->SetRelativeScale3D(ComputedWallScale);
		ExitBlockingWallMesh->SetRelativeLocation(LocalXYOffset);
		AttachUpperWallTiers(ExitBlockingWallMesh);
	}

	if (bPreviewMazeInEditor)
	{
		BuildMazeFromPreset(FMath::Clamp(PresetIndex, 0, 2), false);
		SpawnRoof();
	}
}

void AYureiMaze::ResolveWallDimensions()
{
	ComputedWallScale = FVector::OneVector;
	BaseMeshYawOffset = 0.0f;
	MeshBottomCenterOffset = FVector::ZeroVector;
	RaisedZ = 0.0f;

	if (!WallMesh)
	{
		return;
	}

	const FBox Bounds = WallMesh->GetBoundingBox();
	const FVector BoundsSize = Bounds.GetSize();
	const bool bMeshRunsAlongY = BoundsSize.Y > BoundsSize.X;
	BaseMeshYawOffset = bMeshRunsAlongY ? 90.0f : 0.0f;

	const float MeshLength = FMath::Max(BoundsSize.X, BoundsSize.Y);
	const float MeshHeight = BoundsSize.Z;

	if (bAutoSizeFromWallMesh)
	{
		if (MeshLength > KINDA_SMALL_NUMBER)
		{
			CellSize = MeshLength;
		}
		if (MeshHeight > KINDA_SMALL_NUMBER)
		{
			WallHeight = MeshHeight;
		}
	}
	else
	{
		const float LengthScale = (MeshLength > KINDA_SMALL_NUMBER) ? (CellSize / MeshLength) : 1.0f;
		const float HeightScale = (MeshHeight > KINDA_SMALL_NUMBER) ? (WallHeight / MeshHeight) : 1.0f;

		ComputedWallScale = bMeshRunsAlongY
			? FVector(1.0f, LengthScale, HeightScale)
			: FVector(LengthScale, 1.0f, HeightScale);
	}

	// Local-space offset from the mesh pivot to its true bottom-center
	MeshBottomCenterOffset = FVector(Bounds.GetCenter().X, Bounds.GetCenter().Y, Bounds.Min.Z);
	RaisedZ = -(MeshBottomCenterOffset.Z * ComputedWallScale.Z);
}

void AYureiMaze::BeginPlay()
{
	Super::BeginPlay();

	ClearGeneratedMaze();
	ResolveWallDimensions();

	const float SunkZ = GetSunkZ();
	const float OffsetX = -(MeshBottomCenterOffset.X * ComputedWallScale.X);
	const float OffsetY = -(MeshBottomCenterOffset.Y * ComputedWallScale.Y);

	if (NoReturnWallAnchor)
	{
		NoReturnWallAnchor->SetRelativeLocationAndRotation(
			FVector(MazeCols * CellSize, 1.5f * CellSize, 0.0f),
			FRotator(0.0f, 90.0f + BaseMeshYawOffset, 0.0f)
		);
	}
	if (ExitBlockingWallAnchor)
	{
		ExitBlockingWallAnchor->SetRelativeLocationAndRotation(
			FVector((MazeCols + 0.5f) * CellSize, 2.0f * CellSize, 0.0f),
			FRotator(0.0f, BaseMeshYawOffset, 0.0f)
		);
	}

	// NoReturnWall starts sunk (open)
	NoReturnEntry.MeshComp = NoReturnWallMesh;
	NoReturnEntry.CurrentZ = SunkZ;
	NoReturnEntry.TargetZ = SunkZ;
	if (NoReturnWallMesh)
	{
		if (WallMesh)
		{
			NoReturnWallMesh->SetStaticMesh(WallMesh);
		}
		NoReturnWallMesh->SetRelativeScale3D(ComputedWallScale);
		NoReturnWallMesh->SetRelativeLocation(FVector(OffsetX, OffsetY, SunkZ));
		AttachUpperWallTiers(NoReturnWallMesh);
	}

	// ExitBlockingWall starts raised (blocking)
	ExitBlockingEntry.MeshComp = ExitBlockingWallMesh;
	ExitBlockingEntry.CurrentZ = RaisedZ;
	ExitBlockingEntry.TargetZ = RaisedZ;
	if (ExitBlockingWallMesh)
	{
		if (WallMesh)
		{
			ExitBlockingWallMesh->SetStaticMesh(WallMesh);
		}
		ExitBlockingWallMesh->SetRelativeScale3D(ComputedWallScale);
		ExitBlockingWallMesh->SetRelativeLocation(FVector(OffsetX, OffsetY, RaisedZ));
		AttachUpperWallTiers(ExitBlockingWallMesh);
	}

	const TArray<TArray<FString>>& Presets = GetMazePresets();
	const int32 ChosenPreset = bPickRandomPreset
		? FMath::RandRange(0, Presets.Num() - 1)
		: FMath::Clamp(PresetIndex, 0, Presets.Num() - 1);

	BuildMazeFromPreset(ChosenPreset, true);
	SpawnRoof();
	SpawnBellsPickup();
	SpawnLamps(Presets[ChosenPreset]);
}

void AYureiMaze::SpawnBellsPickup()
{
	if (!BellsPickupClass || !GetWorld())
	{
		return;
	}

	const FVector LocalLoc(
		(BellsSpawnCell.X + 0.5f) * CellSize,
		(BellsSpawnCell.Y + 0.5f) * CellSize,
		BellsSpawnZOffset
	);
	const FTransform SpawnTransform(GetActorRotation(), GetActorTransform().TransformPosition(LocalLoc));

	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = this;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	SpawnedBellsActor = GetWorld()->SpawnActor<AActor>(BellsPickupClass, SpawnTransform, SpawnParams);
	if (SpawnedBellsActor)
	{
		// Auto-wire BP_BellsPickup's TargetMaze variable to this AYureiMaze instance
		if (FObjectProperty* TargetMazeProp = FindFProperty<FObjectProperty>(SpawnedBellsActor->GetClass(), TEXT("TargetMaze")))
		{
			TargetMazeProp->SetObjectPropertyValue_InContainer(SpawnedBellsActor, this);
		}
	}
}

AActor* AYureiMaze::SpawnSingleLamp(const FVector& LocalLoc, float LocalYaw)
{
	if (!LampActorClass || !GetWorld())
	{
		return nullptr;
	}

	const FRotator WorldRot = (GetActorQuat() * FRotator(0.0f, LocalYaw, 0.0f).Quaternion()).Rotator();
	const FVector WorldLoc = GetActorTransform().TransformPosition(LocalLoc);

	FActorSpawnParameters SpawnParams;
	SpawnParams.Owner = this;
	SpawnParams.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;

	if (AActor* Lamp = GetWorld()->SpawnActor<AActor>(LampActorClass, FTransform(WorldRot, WorldLoc), SpawnParams))
	{
		SpawnedLampActors.Add(Lamp);
		return Lamp;
	}
	return nullptr;
}

void AYureiMaze::SpawnLamps(const TArray<FString>& AsciiGrid)
{
	if (!LampActorClass || !GetWorld())
	{
		return;
	}

	// 1. Exterior perimeter lamps surrounding the 8x4 structure
	if (bSpawnExteriorLamps)
	{
		const int32 Step = FMath::Max(1, ExteriorLampCellSpacing);
		const float MaxX = GridCols * CellSize;
		const float MaxY = GridRows * CellSize;

		// North & South exterior walls
		for (int32 c = 0; c <= GridCols; c += Step)
		{
			const float X = c * CellSize;
			SpawnSingleLamp(FVector(X, -ExteriorLampOffset, 0.0f), -90.0f);
			SpawnSingleLamp(FVector(X, MaxY + ExteriorLampOffset, 0.0f), 90.0f);
		}

		// West exterior wall (flanking Entrance at Row 1 + corners)
		SpawnSingleLamp(FVector(-ExteriorLampOffset, 1.0f * CellSize, 0.0f), 180.0f);
		SpawnSingleLamp(FVector(-ExteriorLampOffset, 2.0f * CellSize, 0.0f), 180.0f);

		// East exterior wall (flanking Exit at Row 3 + upper corner)
		SpawnSingleLamp(FVector(MaxX + ExteriorLampOffset, 1.0f * CellSize, 0.0f), 0.0f);
		SpawnSingleLamp(FVector(MaxX + ExteriorLampOffset, 3.0f * CellSize, 0.0f), 0.0f);
		SpawnSingleLamp(FVector(MaxX + ExteriorLampOffset, 4.0f * CellSize, 0.0f), 0.0f);
	}

	// 2. Interior lamps tucked into static-wall corners to illuminate the roofed maze
	if (bSpawnInteriorLamps)
	{
		const int32 Interval = FMath::Max(1, InteriorLampCellInterval);
		const float Inset = FMath::Clamp(InteriorLampCornerOffset, 25.0f, CellSize * 0.35f);

		for (int32 r = 0; r < MazeRows; ++r)
		{
			for (int32 c = 0; c < MazeCols; ++c)
			{
				// Keep Entrance cell (0,1) and Corridor threshold (6,1) clear
				if ((c == 0 && r == 1) || (c == MazeCols - 1 && r == 1))
				{
					continue;
				}

				if (((c + r * 2) % Interval) != 0)
				{
					continue;
				}

				const bool bWallN = (AsciiGrid[2 * r][2 * c + 1] != TEXT(' '));
				const bool bWallS = (AsciiGrid[2 * r + 2][2 * c + 1] != TEXT(' '));
				const bool bWallW = (AsciiGrid[2 * r + 1][2 * c] != TEXT(' '));
				const bool bWallE = (AsciiGrid[2 * r + 1][2 * c + 2] != TEXT(' '));

				if (!bWallN && !bWallS && !bWallW && !bWallE)
				{
					continue;
				}

				const float LocalX = bWallE ? (CellSize - Inset) : Inset;
				const float LocalY = bWallS ? (CellSize - Inset) : Inset;
				const FVector LampLoc(c * CellSize + LocalX, r * CellSize + LocalY, 0.0f);

				// Face toward the center of the cell
				const FVector ToCellCenter(CellSize * 0.5f - LocalX, CellSize * 0.5f - LocalY, 0.0f);
				const float Yaw = ToCellCenter.Rotation().Yaw;

				SpawnSingleLamp(LampLoc, Yaw);
			}
		}

		// Two corridor lamps: one near the Bells goal (7,0) and one near ExitShoji (7,3)
		SpawnSingleLamp(FVector((MazeCols + 1) * CellSize - Inset, Inset, 0.0f), 135.0f);
		SpawnSingleLamp(FVector(MazeCols * CellSize + Inset, (MazeRows - 1) * CellSize + Inset, 0.0f), 45.0f);
	}
}

void AYureiMaze::BuildMazeFromPreset(int32 Index, bool bIsRuntime)
{
	const TArray<TArray<FString>>& Presets = GetMazePresets();
	const TArray<FString>& Grid = Presets[FMath::Clamp(Index, 0, Presets.Num() - 1)];

	// 1. Optional outer perimeter walls (full 8x4 footprint)
	if (bGeneratePerimeterWalls)
	{
		for (int32 c = 0; c < GridCols; ++c)
		{
			if (UStaticMeshComponent* W = SpawnWallComponent(TEXT("PerimeterN"), FVector((c + 0.5f) * CellSize, 0.0f, 0.0f), FRotator(0.0f, 0.0f, 0.0f)))
			{
				StaticWalls.Add(W);
			}

			if (UStaticMeshComponent* W = SpawnWallComponent(TEXT("PerimeterS"), FVector((c + 0.5f) * CellSize, GridRows * CellSize, 0.0f), FRotator(0.0f, 0.0f, 0.0f)))
			{
				StaticWalls.Add(W);
			}
		}

		// West edge skips Entrance (r = 1); East edge skips ExitShoji (r = 3)
		for (int32 r = 0; r < GridRows; ++r)
		{
			if (r != 1)
			{
				if (UStaticMeshComponent* W = SpawnWallComponent(TEXT("PerimeterW"), FVector(0.0f, (r + 0.5f) * CellSize, 0.0f), FRotator(0.0f, 90.0f, 0.0f)))
				{
					StaticWalls.Add(W);
				}
			}

			if (r != 3)
			{
				if (UStaticMeshComponent* W = SpawnWallComponent(TEXT("PerimeterE"), FVector(GridCols * CellSize, (r + 0.5f) * CellSize, 0.0f), FRotator(0.0f, 90.0f, 0.0f)))
				{
					StaticWalls.Add(W);
				}
			}
		}
	}

	// 2. Permanent dividing walls between Maze (Col 6) and GOAL/EXIT Corridor (Col 7)
	// Row 1 is left open for NoReturnWall
	for (int32 r = 0; r < MazeRows; ++r)
	{
		if (r != 1)
		{
			const FVector Loc(MazeCols * CellSize, (r + 0.5f) * CellSize, 0.0f);
			if (UStaticMeshComponent* DivWall = SpawnWallComponent(TEXT("CorridorDivider"), Loc, FRotator(0.0f, 90.0f, 0.0f)))
			{
				StaticWalls.Add(DivWall);
			}
		}
	}

	// 3. Interior vertical maze walls (Columns 0..6)
	for (int32 r = 0; r < MazeRows; ++r)
	{
		for (int32 c = 0; c < MazeCols - 1; ++c)
		{
			if (Grid[2 * r + 1][2 * c + 2] == TEXT('|'))
			{
				const FVector Loc((c + 1) * CellSize, (r + 0.5f) * CellSize, 0.0f);
				if (UStaticMeshComponent* WallComp = SpawnWallComponent(TEXT("MazeWallV"), Loc, FRotator(0.0f, 90.0f, 0.0f)))
				{
					StaticWalls.Add(WallComp);
				}
			}
		}
	}

	// 4. Interior horizontal maze walls (Columns 0..6)
	for (int32 r = 0; r < MazeRows - 1; ++r)
	{
		for (int32 c = 0; c < MazeCols; ++c)
		{
			if (Grid[2 * r + 2][2 * c + 1] == TEXT('-'))
			{
				const FVector Loc((c + 0.5f) * CellSize, (r + 1) * CellSize, 0.0f);
				if (UStaticMeshComponent* WallComp = SpawnWallComponent(TEXT("MazeWallH"), Loc, FRotator(0.0f, 0.0f, 0.0f)))
				{
					StaticWalls.Add(WallComp);
				}
			}
		}
	}

	// 5. Solve via BFS from Entrance (0, 1) to Corridor Gap (6, 1) and place reveal walls + guide bell
	BuildSolutionTurnsAndRevealWalls(Grid, FIntPoint(0, 1), FIntPoint(MazeCols - 1, 1), bIsRuntime);
}

UStaticMeshComponent* AYureiMaze::SpawnWallComponent(const TCHAR* BaseName, const FVector& RelativeLoc, const FRotator& RelativeRot)
{
	const FName UniqueName = MakeUniqueObjectName(this, UStaticMeshComponent::StaticClass(), BaseName);
	UStaticMeshComponent* Comp = NewObject<UStaticMeshComponent>(this, UniqueName);
	if (!Comp)
	{
		return nullptr;
	}

	const FRotator FinalRot = RelativeRot + FRotator(0.0f, BaseMeshYawOffset, 0.0f);
	const FVector PivotCorrection = FinalRot.RotateVector(MeshBottomCenterOffset * ComputedWallScale);

	Comp->ComponentTags.Add(TEXT("YureiMazeGenerated"));
	Comp->SetMobility(EComponentMobility::Movable);
	Comp->SetupAttachment(MazeRoot);
	Comp->SetRelativeLocationAndRotation(RelativeLoc - PivotCorrection, FinalRot);
	Comp->SetRelativeScale3D(ComputedWallScale);
	if (WallMesh)
	{
		Comp->SetStaticMesh(WallMesh);
	}
	Comp->RegisterComponent();

	AttachUpperWallTiers(Comp);
	return Comp;
}

void AYureiMaze::BuildSolutionTurnsAndRevealWalls(const TArray<FString>& AsciiGrid, const FIntPoint& StartCell, const FIntPoint& GoalCell, bool bIsRuntime)
{
	TQueue<FIntPoint> Frontier;
	TMap<FIntPoint, FIntPoint> CameFrom;

	Frontier.Enqueue(StartCell);
	CameFrom.Add(StartCell, StartCell);

	static const FIntPoint Dirs[4] = {
		FIntPoint(1, 0), FIntPoint(-1, 0), FIntPoint(0, 1), FIntPoint(0, -1)
	};

	bool bFound = false;
	while (!Frontier.IsEmpty())
	{
		FIntPoint Current;
		Frontier.Dequeue(Current);

		if (Current == GoalCell)
		{
			bFound = true;
			break;
		}

		for (const FIntPoint& Dir : Dirs)
		{
			const FIntPoint Next = Current + Dir;
			if (Next.X < 0 || Next.X >= MazeCols || Next.Y < 0 || Next.Y >= MazeRows)
			{
				continue;
			}
			if (CameFrom.Contains(Next))
			{
				continue;
			}

			const int32 WallRow = (2 * Current.Y + 1) + Dir.Y;
			const int32 WallCol = (2 * Current.X + 1) + Dir.X;
			if (AsciiGrid[WallRow][WallCol] != TEXT(' '))
			{
				continue;
			}

			CameFrom.Add(Next, Current);
			Frontier.Enqueue(Next);
		}
	}

	if (!bFound)
	{
		return;
	}

	TArray<FIntPoint> SolutionPath;
	FIntPoint Step = GoalCell;
	while (Step != StartCell)
	{
		SolutionPath.Add(Step);
		Step = CameFrom[Step];
	}
	SolutionPath.Add(StartCell);
	Algo::Reverse(SolutionPath);

	for (int32 i = 1; i < SolutionPath.Num() - 1; ++i)
	{
		const FIntPoint DirIn = SolutionPath[i] - SolutionPath[i - 1];
		const FIntPoint DirOut = SolutionPath[i + 1] - SolutionPath[i];

		if (DirIn == DirOut)
		{
			continue;
		}

		const FVector EdgeMidpoint(
			(SolutionPath[i].X + 0.5f + DirOut.X * 0.5f) * CellSize,
			(SolutionPath[i].Y + 0.5f + DirOut.Y * 0.5f) * CellSize,
			0.0f
		);
		const FRotator EdgeRot = (DirOut.X != 0) ? FRotator(0.0f, 90.0f, 0.0f) : FRotator(0.0f, 0.0f, 0.0f);

		int32 WallIdx = INDEX_NONE;
		if (UStaticMeshComponent* RevealWall = SpawnWallComponent(TEXT("PathRevealWall"), EdgeMidpoint, EdgeRot))
		{
			FMovingWallEntry Entry;
			Entry.MeshComp = RevealWall;
			Entry.CurrentZ = RaisedZ;
			Entry.TargetZ = RaisedZ;
			WallIdx = PathRevealWalls.Add(Entry);
		}

		if (!bIsRuntime)
		{
			continue;
		}

		const FVector CornerLoc(
			(SolutionPath[i].X + 0.5f) * CellSize,
			(SolutionPath[i].Y + 0.5f) * CellSize,
			120.0f
		);
		const int32 WaypointIdx = GuideWaypoints.Add(CornerLoc);

		const FName TriggerName = MakeUniqueObjectName(this, USphereComponent::StaticClass(), TEXT("TurnRevealTrigger"));
		if (USphereComponent* Trigger = NewObject<USphereComponent>(this, TriggerName))
		{
			Trigger->ComponentTags.Add(TEXT("YureiMazeGenerated"));
			Trigger->SetupAttachment(MazeRoot);
			Trigger->SetRelativeLocation(CornerLoc);
			Trigger->InitSphereRadius(CellSize * TurnTriggerRadiusScale);
			Trigger->SetCollisionEnabled(ECollisionEnabled::QueryOnly);
			Trigger->SetCollisionObjectType(ECC_WorldDynamic);
			Trigger->SetCollisionResponseToAllChannels(ECR_Ignore);
			Trigger->SetCollisionResponseToChannel(ECC_Pawn, ECR_Overlap);
			Trigger->SetGenerateOverlapEvents(true);
			Trigger->OnComponentBeginOverlap.AddDynamic(this, &AYureiMaze::OnTurnTriggerOverlap);
			Trigger->RegisterComponent();
			TurnTriggers.Add(Trigger);

			FTurnRevealNode Node;
			Node.WaypointIndex = WaypointIdx;
			Node.RevealWallIndex = WallIdx;
			Node.bRevealed = false;
			TriggerToRevealMap.Add(Trigger, Node);
		}
	}

	// Final waypoint is the BellsPickup location in the corridor
	if (bIsRuntime)
	{
		const FVector BellsLoc(
			(BellsSpawnCell.X + 0.5f) * CellSize,
			(BellsSpawnCell.Y + 0.5f) * CellSize,
			FMath::Max(BellsSpawnZOffset, 120.0f)
		);
		GuideWaypoints.Add(BellsLoc);

		if (TurnBellSound && GuideWaypoints.Num() > 0)
		{
			const FName AudioName = MakeUniqueObjectName(this, UAudioComponent::StaticClass(), TEXT("GuideBellAudio"));
			GuideBellAudio = NewObject<UAudioComponent>(this, AudioName);
			if (GuideBellAudio)
			{
				GuideBellAudio->ComponentTags.Add(TEXT("YureiMazeGenerated"));
				GuideBellAudio->SetMobility(EComponentMobility::Movable);
				GuideBellAudio->SetupAttachment(MazeRoot);
				GuideBellAudio->SetRelativeLocation(GuideWaypoints[0]);
				GuideBellAudio->SetSound(TurnBellSound);
				GuideBellAudio->bAutoActivate = true;
				GuideBellAudio->RegisterComponent();
			}
		}
	}
}

void AYureiMaze::OnTurnTriggerOverlap(UPrimitiveComponent* OverlappedComp, AActor* OtherActor,
	UPrimitiveComponent* OtherComp, int32 OtherBodyIndex, bool bFromSweep, const FHitResult& SweepResult)
{
	if (bGoalReached || !OtherActor || !Cast<APawn>(OtherActor))
	{
		return;
	}

	USphereComponent* Trigger = Cast<USphereComponent>(OverlappedComp);
	if (!Trigger)
	{
		return;
	}

	FTurnRevealNode* Node = TriggerToRevealMap.Find(Trigger);
	if (!Node)
	{
		return;
	}

	bool bNeedsTick = false;

	if (!Node->bRevealed && PathRevealWalls.IsValidIndex(Node->RevealWallIndex))
	{
		Node->bRevealed = true;
		FMovingWallEntry& WallEntry = PathRevealWalls[Node->RevealWallIndex];
		WallEntry.TargetZ = GetSunkZ();

		if (WallLowerSound && WallEntry.MeshComp)
		{
			UGameplayStatics::PlaySoundAtLocation(this, WallLowerSound, WallEntry.MeshComp->GetComponentLocation());
		}

		bNeedsTick = true;
	}

	// Advance the single guide bell to the next corner (plays once it arrives there)
	if (Node->WaypointIndex != INDEX_NONE && CurrentGuideWaypointIndex <= Node->WaypointIndex)
	{
		CurrentGuideWaypointIndex = FMath::Min(Node->WaypointIndex + 1, GuideWaypoints.Num() - 1);
		bPendingBellPlayAtWaypoint = true;
		bNeedsTick = true;
	}

	if (bNeedsTick)
	{
		SetActorTickEnabled(true);
	}
}

void AYureiMaze::OnBellObtained()
{
	if (bGoalReached)
	{
		return;
	}
	bGoalReached = true;

	RaiseNoReturnWall();
	LowerExitWall();
	SilenceMazeBells();
}

void AYureiMaze::RaiseNoReturnWall()
{
	NoReturnEntry.TargetZ = RaisedZ;
	SetActorTickEnabled(true);
}

void AYureiMaze::LowerExitWall()
{
	ExitBlockingEntry.TargetZ = GetSunkZ();
	if (WallLowerSound && ExitBlockingEntry.MeshComp)
	{
		UGameplayStatics::PlaySoundAtLocation(this, WallLowerSound, ExitBlockingEntry.MeshComp->GetComponentLocation());
	}
	SetActorTickEnabled(true);
}

void AYureiMaze::SilenceMazeBells()
{
	if (GuideBellAudio && GuideBellAudio->IsPlaying())
	{
		GuideBellAudio->FadeOut(1.0f, 0.0f);
	}
}

void AYureiMaze::Tick(float DeltaTime)
{
	Super::Tick(DeltaTime);

	bool bAnyMoving = false;
	bAnyMoving |= UpdateWallEntry(NoReturnEntry, DeltaTime);
	bAnyMoving |= UpdateWallEntry(ExitBlockingEntry, DeltaTime);

	for (FMovingWallEntry& Entry : PathRevealWalls)
	{
		bAnyMoving |= UpdateWallEntry(Entry, DeltaTime);
	}

	// Zip the single guide bell toward its current target waypoint
	if (GuideBellAudio && GuideWaypoints.IsValidIndex(CurrentGuideWaypointIndex))
	{
		const FVector CurrentLoc = GuideBellAudio->GetRelativeLocation();
		const FVector TargetLoc = GuideWaypoints[CurrentGuideWaypointIndex];

		if (!CurrentLoc.Equals(TargetLoc, 1.0f))
		{
			const FVector NewLoc = FMath::VInterpConstantTo(CurrentLoc, TargetLoc, DeltaTime, BellMoveSpeed);
			GuideBellAudio->SetRelativeLocation(NewLoc);
			bAnyMoving = true;
		}
		else if (bPendingBellPlayAtWaypoint)
		{
			bPendingBellPlayAtWaypoint = false;
			if (!bGoalReached && GuideBellAudio->GetPlayState() == EAudioComponentPlayState::Stopped)
			{
				GuideBellAudio->Play();
			}
		}
	}

	if (!bAnyMoving)
	{
		SetActorTickEnabled(false);
	}
}

bool AYureiMaze::UpdateWallEntry(FMovingWallEntry& Entry, float DeltaTime)
{
	if (!Entry.MeshComp)
	{
		return false;
	}

	if (FMath::IsNearlyEqual(Entry.CurrentZ, Entry.TargetZ, 0.5f))
	{
		Entry.CurrentZ = Entry.TargetZ;
		FVector Loc = Entry.MeshComp->GetRelativeLocation();
		Loc.Z = Entry.CurrentZ;
		Entry.MeshComp->SetRelativeLocation(Loc);
		return false;
	}

	Entry.CurrentZ = FMath::FInterpConstantTo(Entry.CurrentZ, Entry.TargetZ, DeltaTime, WallMoveSpeed);
	FVector Loc = Entry.MeshComp->GetRelativeLocation();
	Loc.Z = Entry.CurrentZ;
	Entry.MeshComp->SetRelativeLocation(Loc);
	return true;
}