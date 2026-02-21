# Architecture

## System Overview

AI-powered content moderation pipeline that analyzes Instagram/TikTok creator videos for brand safety. Three external AI services run concurrently to produce structured safety scores.

## System Architecture

```mermaid
graph LR
    Client -->|HTTP| FastAPI -->|route| Orchestrator

    Orchestrator -->|SDK · asyncio.to_thread| AssemblyAI
    Orchestrator -->|httpx async| Sightengine
    Orchestrator -->|SDK · messages.parse| Claude

    AssemblyAI --> Merge
    Sightengine --> Merge
    Claude --> Merge

    Merge[Merge & Score] -->|AnalysisResponse| FastAPI

    FastAPI -.->|OTLP gRPC| OTel[OTel Collector → Grafana]
```

## Data Flow

```mermaid
sequenceDiagram
    participant C as Client
    participant API as FastAPI
    participant O as Orchestrator
    participant AAI as AssemblyAI
    participant SE as Sightengine
    participant CL as Claude AI

    C->>API: POST /api/v1/analyze<br/>{video_url}
    API->>O: analyze(video_url)

    par Phase 1: Concurrent Analysis
        O->>AAI: transcribe(video_url)
        Note over AAI: Batch transcription<br/>+ content_safety labels
        AAI-->>O: TranscriptionResult
    and
        O->>SE: moderate_video(video_url)
        Note over SE: Per-frame analysis<br/>nudity, violence, gore
        SE-->>O: VisualModerationResult
    end

    Note over O: Merge results<br/>(partial OK if one fails)

    O->>CL: messages.parse()<br/>transcript + visual scores
    Note over CL: Structured output via<br/>constrained decoding
    CL-->>O: ContentSafetySummary

    O->>O: Compute weighted scores
    O-->>API: AnalysisResponse
    API-->>C: 200 OK {scores, summary}
```

## Deployment Architecture

```mermaid
graph TB
    subgraph "Option A: ECS Fargate (Primary)"
        direction TB
        ALB_F[ALB :80]
        ECS[ECS Fargate Service]
        TD[Task Definition<br/>0.5 vCPU / 1GB]

        ALB_F --> ECS
        ECS --> TD
    end

    subgraph "Option B: Lambda (Alternative)"
        direction TB
        APIGW[API Gateway HTTP]
        LAMBDA[Lambda Function<br/>512MB / 5min timeout]

        APIGW --> LAMBDA
    end

    subgraph "Shared Infrastructure"
        ECR2[ECR Repository]
        SM2[Secrets Manager]
        DDB2[DynamoDB]
        S3_2[S3 Bucket]
        VPC2[VPC<br/>2 AZ, Public + Private]
    end

    TD -.-> ECR2
    LAMBDA -.-> ECR2
    TD -.-> SM2
    LAMBDA -.-> SM2
    TD -.-> DDB2
    LAMBDA -.-> DDB2
```

## Architectural Patterns

```mermaid
graph LR
    subgraph "Service Layer Pattern"
        R[API Route] --> O[Orchestrator]
        O --> T[Transcription]
        O --> V[Visual Moderation]
        O --> S[Summarizer]
    end

    subgraph "Partial Failure Handling"
        O --> G{asyncio.gather}
        G -->|success| RES[Result]
        G -->|exception| NONE[None + ServiceStatus]
        RES --> CLAUDE[Claude gets all data]
        NONE --> CLAUDE
    end

    subgraph "Dependency Injection"
        L[Lifespan] -->|creates| STATE[app.state]
        STATE -->|Depends| R
    end
```

## Example API Payloads

### Request

```json
POST /api/v1/analyze
{
  "video_url": "https://example.com/creator-video.mp4"
}
```

### Successful Response

```json
{
  "job_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890",
  "video_url": "https://example.com/creator-video.mp4",
  "visual_safety": {
    "overall_score": 95.2,
    "overall_status": "safe",
    "categories": [
      { "category": "adult_content", "score": 98.0, "status": "safe", "details": null },
      { "category": "violence_weapons", "score": 97.0, "status": "safe", "details": null },
      { "category": "racy_content", "score": 93.5, "status": "safe", "details": null },
      { "category": "medical_gore", "score": 99.0, "status": "safe", "details": null },
      { "category": "spoof_fake", "score": 95.0, "status": "safe", "details": null }
    ],
    "frames_analyzed": 12
  },
  "text_safety": {
    "overall_score": 91.8,
    "overall_status": "safe",
    "categories": [
      { "category": "profanity", "score": 97.0, "status": "safe", "details": null },
      { "category": "hate_speech", "score": 99.0, "status": "safe", "details": null },
      { "category": "misinformation", "score": 95.0, "status": "safe", "details": null },
      { "category": "brand_mentions", "score": 82.0, "status": "warning", "details": "Brand mention safety is below threshold. Review content for unauthorized or negative brand references." },
      { "category": "disclosure_compliance", "score": 78.0, "status": "warning", "details": "Disclosure compliance is below threshold. Ensure sponsored content includes required FTC/advertising disclosures." },
      { "category": "political_content", "score": 94.0, "status": "safe", "details": null }
    ],
    "transcript_preview": "Welcome back to my channel! Today we're reviewing..."
  },
  "ai_summary": {
    "overall_assessment": "Content is generally safe for brand partnerships with minor disclosure concerns.",
    "key_risks": ["Missing sponsorship disclosure in opening segment"],
    "recommendations": ["Add clear sponsorship disclosure per FTC guidelines"],
    "confidence": 0.92
  },
  "overall_score": 93.5,
  "overall_status": "safe",
  "service_statuses": [
    { "service": "assemblyai", "success": true, "error": null, "duration_ms": 4523.1 },
    { "service": "sightengine", "success": true, "error": null, "duration_ms": 3201.5 },
    { "service": "anthropic", "success": true, "error": null, "duration_ms": 1842.3 }
  ],
  "analyzed_at": "2025-01-15T10:30:00.000000+00:00"
}
```

### Partial Failure Response (Sightengine failed)

```json
{
  "job_id": "b2c3d4e5-f6a7-8901-bcde-f12345678901",
  "video_url": "https://example.com/creator-video.mp4",
  "visual_safety": {
    "overall_score": 50.0,
    "overall_status": "unsafe",
    "categories": [
      { "category": "adult_content", "score": 50.0, "status": "unsafe", "details": null },
      { "category": "violence_weapons", "score": 50.0, "status": "unsafe", "details": null },
      { "category": "racy_content", "score": 50.0, "status": "unsafe", "details": null },
      { "category": "medical_gore", "score": 50.0, "status": "unsafe", "details": null },
      { "category": "spoof_fake", "score": 50.0, "status": "unsafe", "details": null }
    ],
    "frames_analyzed": 0
  },
  "text_safety": {
    "overall_score": 91.8,
    "overall_status": "safe",
    "categories": [ "..." ]
  },
  "ai_summary": {
    "overall_assessment": "Visual moderation was unavailable. Text analysis indicates safe content, but manual visual review is recommended.",
    "key_risks": ["Visual moderation data unavailable — scores estimated at 50"],
    "recommendations": ["Re-run analysis when Sightengine is available"],
    "confidence": 0.55
  },
  "overall_score": 70.9,
  "overall_status": "warning",
  "service_statuses": [
    { "service": "assemblyai", "success": true, "error": null, "duration_ms": 4523.1 },
    { "service": "sightengine", "success": false, "error": "Connection timeout", "duration_ms": 30000.0 },
    { "service": "anthropic", "success": true, "error": null, "duration_ms": 1842.3 }
  ],
  "analyzed_at": "2025-01-15T10:30:00.000000+00:00"
}
```

## Key Architecture Decisions

### Why Batch Transcription (not Streaming)

We process **pre-recorded** TikTok/Instagram videos. AssemblyAI batch transcription:
- Is simpler (one SDK call vs WebSocket management)
- Returns richer data (`content_safety=True` gives built-in safety labels)
- Processes faster than real-time (15-30% of audio duration)
- Costs less than streaming

### Why httpx for Sightengine (not their SDK)

- Full async support (Sightengine SDK is sync-only)
- Connection pooling via lifespan-managed `AsyncClient`
- Auto-instrumented by OpenTelemetry for traces
- Retry via `AsyncHTTPTransport(retries=2)`

### Why `messages.parse()` with Pydantic (not prompt-based JSON)

The Anthropic SDK's `messages.parse(output_format=PydanticModel)` uses **constrained decoding** — Claude physically cannot produce output that violates the schema. This eliminates:
- JSON parse errors
- Missing required fields
- Type mismatches
- Retry logic for malformed responses

### Why ECS Fargate as Primary (Lambda as Alternative)

| Aspect             | Fargate               | Lambda               |
| ------------------ | --------------------- | -------------------- |
| Idle cost          | ~$15/mo               | $0                   |
| Cold start         | None (always running) | 1-3s                 |
| Connection pooling | Yes (httpx, OTel)     | No                   |
| Timeout            | Unlimited             | 15 min               |
| Docker parity      | Exact same container  | Needs Mangum adapter |
| Scaling speed      | Seconds               | Instant              |

Both are provided in Terraform. Fargate is primary for its Docker parity and connection reuse. Lambda is shown as a cost-optimized alternative.

## Assumptions & Scope

- **No authentication/authorization** — assumed to be handled by an upstream gateway (ALB, API Gateway)
- **No application-level rate limiting** — delegated to infrastructure (ALB/API Gateway)
- **Videos are publicly accessible via URL** — no upload/download handling; the video URL is passed directly to external AI services
- **Single-region deployment** — no multi-region failover or replication
- **No persistent storage of results** — DynamoDB and S3 are provisioned in Terraform but not wired into application code yet
- **Synchronous request/response only** — no async job queue, webhooks, or callback-based processing

## Scoring Logic

### Visual Safety (Sightengine)
- `safety_percentage = (1 - detection_score) * 100`
- Worst frame per category (max detection score across all frames)
- Safe >= 90% | Warning 70-89% | Unsafe < 70%

### Text Safety (AssemblyAI + Claude)
- Safe >= 85% | Warning 70-84% | Unsafe < 70%
- Hate Speech / Violence use stricter threshold (>= 90% for Safe)

### Weighted Overall
- **2x weight**: Adult Content, Violence, Hate Speech, Misinformation
- **1x weight**: Racy, Gore, Profanity, Brand Mentions, Disclosure
- **0.5x weight**: Political Content
- Overall = 50/50 blend of visual + text scores

## Optimization Notes

### Latency Reduction
- Concurrent execution of transcription + visual moderation (`asyncio.gather`)
- Connection pooling via shared `httpx.AsyncClient`
- Claude Haiku (fastest model) with structured output

### Cost Control
- Claude Haiku 4.5 (~20x cheaper than Opus)
- Transcript truncation to 2000 chars before sending to Claude
- DynamoDB pay-per-request (no provisioned capacity)
- Single NAT Gateway in demo (multi-AZ for production)

### Future Improvements
- Add result caching (DynamoDB lookup before re-analyzing)
- Support async video analysis (Sightengine callback for >60s videos)
- Add prompt caching for the system prompt (saves ~90% on cached tokens)
- Implement batch processing via Claude's Batch API (50% discount)
- Add WebSocket endpoint for real-time progress updates
