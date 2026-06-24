/**
 * Repository Pattern Index
 * Central exports for all repository classes
 */

export { marketDataRepo, MarketDataRepository } from './marketDataRepository'
export type { MarketDataFilter } from './marketDataRepository'

export { featuresRepo, FeaturesRepository } from './featuresRepository'
export type { FeatureFilter } from './featuresRepository'

export { predictionsRepo, PredictionsRepository } from './predictionsRepository'
export type { PredictionFilter, PredictionAccuracy } from './predictionsRepository'

export { ingestionLogRepo, IngestionLogRepository } from './ingestionLogRepository'
export type { IngestionLogFilter } from './ingestionLogRepository'

export { fvgDetectionRepo, FvgDetectionRepository } from './fvgDetectionRepository'
export type {
  FvgDetectionCreateInput,
  FvgDetectionFilters,
  FvgWinRateStats
} from './fvgDetectionRepository'

export { researchUsersRepo, ResearchUsersRepository } from './researchUsersRepository'
export type {
  ResearchUserUpsertInput,
  ResearchUserIdentity
} from './researchUsersRepository'

export { researchJobsRepo, ResearchJobsRepository } from './researchJobsRepository'
export type {
  ResearchJobCreateInput,
  ResearchJobCreated,
  ResearchJobSummary
} from './researchJobsRepository'

export {
  researchLifecycleRepo,
  ResearchLifecycleRepository
} from './researchLifecycleRepository'
export type {
  ResearchStage,
  ResearchJobStatus,
  AppendProgressInput,
  ProgressRow,
  ResolvedVerdictKind,
  AuditVerdict,
  UpsertFindingInput,
  Finding,
  IntakeVerdictRow,
  ResolvedVerdictRow,
  UserVerdictRow
} from './researchLifecycleRepository'

export {
  researchCatalogRepo,
  ResearchCatalogRepository
} from './researchCatalogRepository'
export type {
  CatalogKind,
  CatalogSource,
  CatalogAuditVerdict,
  CatalogUpsertInput,
  CatalogEntry
} from './researchCatalogRepository'
