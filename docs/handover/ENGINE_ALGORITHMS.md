# Recommendation Engine Mathematical & Algorithmic Specifications

## 1. Overview of the Scoring Hierarchy

The engine implements a **Tiered Relevance-First Model (v2.0)** configured in [`src/config/scoring_weights.yaml`](file:///c:/Users/shset/OneDrive/Desktop/MyProjects/recommendation_engine/src/config/scoring_weights.yaml).

The score computation separates **Buyer Relevance** (65%) from **Commercial Attractiveness** (35%):
$$\text{FinalScore} = W_{\text{relevance}} \cdot S_{\text{relevance}} + W_{\text{commercial}} \cdot S_{\text{commercial}}$$
Where:
- $W_{\text{relevance}} = 0.65$
- $W_{\text{commercial}} = 0.35$

This ensures that a title matching the buyer's explicit genre/thematic brief will strictly outrank an irrelevant commercial blockbuster. Among relevant titles, commercial demand and star power act as deterministic tiebreakers.

---

## 2. Stage 3: Semantic Content Matching & Embedding Mathematics

### 2.1 Multi-Vector Token Encoding (ColBERT MaxSim)
- **Model:** `answerdotai/answerai-colbert-small-v1` (96-dimensional multi-vector per token representation).
- **Fallback Encoder:** SentenceTransformers `all-MiniLM-L6-v2` (384-dimensional dense representation).
- **Brief Query Synthesis:**
  The brief text is normalized and enriched with similarity title tokens:
  $$\text{QueryText} = \text{brief.semantic\_intent} + \text{" "} + \text{brief.content\_preferences} + \text{" "} + \text{similarity\_titles}$$
- **Token Embeddings:**
  - Query Matrix: $\mathbf{Q} \in \mathbb{R}^{N_q \times 96}$ (where $N_q$ is the number of query tokens).
  - Document Matrix: $\mathbf{D} \in \mathbb{R}^{N_d \times 96}$ (where $N_d$ is the number of document/synopsis tokens).
- **MaxSim Operator:**
  For each query token $i \in \{1, \dots, N_q\}$, compute the maximum dot product across all document tokens $j \in \{1, \dots, N_d\}$:
  $$\text{MaxSim}(\mathbf{Q}, \mathbf{D}) = \sum_{i=1}^{N_q} \max_{j \in \{1, \dots, N_d\}} (\mathbf{Q}_i \cdot \mathbf{D}_j^\top)$$
- **Normalized Semantic Score:**
  $$S_{\text{semantic}} = \max\left(0.0, \min\left(1.0, \frac{\text{MaxSim}(\mathbf{Q}, \mathbf{D})}{N_q}\right)\right)$$

### 2.2 Exploration Injection
To prevent catalog stagnation, the semantic candidate generator allocates an exploration fraction ($\eta = 0.10$):
- $K_{\text{semantic}} = \lfloor K \cdot (1 - \eta) \rfloor$ (Top scoring candidates)
- $K_{\text{explore}} = K - K_{\text{semantic}}$ (Uniform random sample from the remaining candidate pool)

---

## 3. Stage 4: Multi-Factor Scoring Formulation

### 3.1 Relevance Tier Factors ($S_{\text{relevance}}$)
$$S_{\text{relevance}} = 0.35 \cdot S_{\text{genre}} + 0.30 \cdot S_{\text{semantic}} + 0.20 \cdot S_{\text{talent}} + 0.15 \cdot S_{\text{language}}$$

#### A. Genre Match ($S_{\text{genre}}$)
Let $\mathcal{G}_{\text{brief}}$ be requested genres and $\mathcal{G}_{\text{title}}$ be title genres:
- If $\mathcal{G}_{\text{brief}} = \emptyset \implies S_{\text{genre}} = 0.50$ (Neutral baseline).
- Otherwise, weighted overlap:
  $$S_{\text{genre}} = \frac{|\mathcal{G}_{\text{brief}} \cap \mathcal{G}_{\text{title}}|}{|\mathcal{G}_{\text{brief}}|}$$

#### B. Talent Match ($S_{\text{talent}}$)
Let $\mathcal{T}_{\text{brief}}$ be requested talent names and $\mathcal{T}_{\text{title}}$ be cast/director names:
- Normalization: String stripped of whitespace, lowercase ASCII: $\text{norm}(t) = \text{re.sub}(r'[\^a-z0-9]', '', \text{unicodedata}(t))$.
- If $\mathcal{T}_{\text{brief}} = \emptyset \implies S_{\text{talent}} = 0.50$ (Neutral baseline).
- If `match_type == ANY`:
  $$S_{\text{talent}} = \begin{cases} 1.0 & \text{if } |\text{norm}(\mathcal{T}_{\text{brief}}) \cap \text{norm}(\mathcal{T}_{\text{title}})| \ge 1 \\ 0.0 & \text{otherwise} \end{cases}$$
- If `match_type == ALL`:
  $$S_{\text{talent}} = \frac{|\text{norm}(\mathcal{T}_{\text{brief}}) \cap \text{norm}(\mathcal{T}_{\text{title}})|}{|\mathcal{T}_{\text{brief}}|}$$

#### C. Language Match ($S_{\text{language}}$)
- Exact master language match $\implies 1.0$.
- Subtitle or Dubbing language match $\implies 0.70$.
- Unknown/unspecified $\implies 0.50$.
- Mismatch without localization $\implies 0.00$.

---

### 3.2 Commercial Tier Factors ($S_{\text{commercial}}$)
$$S_{\text{commercial}} = 0.30 \cdot S_{\text{demand}} + 0.25 \cdot S_{\text{star}} + 0.20 \cdot S_{\text{asset}} + 0.15 \cdot S_{\text{buyer}} + 0.10 \cdot S_{\text{budget}}$$

#### A. Demand Velocity ($S_{\text{demand}}$)
Demand signals are ingested from Box Office, Streaming Ranks, and Social Signals:
1. **Rank Normalization:**
   $$r_{\text{norm}} = 1.0 - \min\left(1.0, \frac{\text{rank} - 1}{99}\right)$$
2. **Multi-Source Aggregation:**
   $$V_{\text{raw}} = \sum_{s \in \mathcal{S}} w_s \cdot r_{\text{norm}, s} \quad \text{where } \sum w_s = 1.0$$
3. **Freshness Decay:**
   $$V_{\text{decayed}} = V_{\text{raw}} \cdot e^{-\lambda \Delta t} \quad \text{where } \lambda = \frac{\ln(2)}{180 \text{ days}}$$
4. **Territory Resolution & Fallback:**
   - If territory demand exists $\implies S_{\text{demand}} = V_{\text{decayed, territory}}$, `demand_is_fallback = False`.
   - If missing $\implies S_{\text{demand}} = 0.85 \cdot V_{\text{decayed, GLOBAL}}$, `demand_is_fallback = True`.
   - If no demand records exist $\implies S_{\text{demand}} = 0.50$, `demand_is_fallback = True`.

#### B. Star Power ($S_{\text{star}}$)
$$S_{\text{star}} = \min\left(1.0, \frac{\max_{c \in \text{Cast}} \text{TMDB\_Popularity}(c)}{50.0}\right)$$

#### C. Asset Readiness ($S_{\text{asset}}$)
- 4K Master + Subtitles + Dubbing Ready $\implies 1.00$.
- HD Master + Subtitles Ready $\implies 0.80$.
- Master Only $\implies 0.60$.
- Ingest in Progress $\implies 0.40$.

#### D. Buyer Fit ($S_{\text{buyer}}$)
Cosine similarity between title embedding $\mathbf{v}_{\text{title}}$ and the centroid of the buyer's historical acquisitions $\mathbf{c}_{\text{buyer}}$:
$$S_{\text{buyer}} = \frac{\mathbf{v}_{\text{title}} \cdot \mathbf{c}_{\text{buyer}}}{\|\mathbf{v}_{\text{title}}\| \|\mathbf{c}_{\text{buyer}}\|}$$
*(Defaults to $0.50$ with `buyer_fit_is_fallback = True` for cold-start buyers).*

#### E. Budget Fit ($S_{\text{budget}}$)
Let $P$ be the title license price and $B$ be `budget_max`:
- If $P \le B \implies S_{\text{budget}} = 1.0 - 0.20 \cdot \frac{P}{B}$.
- If $P > B$:
  $$\text{Ratio} = \frac{P}{B}$$
  $$S_{\text{budget}} = \max\left(0.0, 1.0 - \frac{\text{Ratio} - 1.0}{\text{over\_budget\_max} - 1.0}\right)^{\text{over\_budget\_decay}}$$
  *(Configured: `over_budget_max = 1.5`, `over_budget_decay = 0.5`).*

---

## 4. Final Effective Weights Table

| Factor | Tier | Intra-Tier Weight | Effective Final Weight |
|---|---|---|---|
| `genre_match` | Relevance (65%) | 0.35 | **0.2275** |
| `semantic_match` | Relevance (65%) | 0.30 | **0.1950** |
| `talent_match` | Relevance (65%) | 0.20 | **0.1300** |
| `language_match` | Relevance (65%) | 0.15 | **0.0975** |
| `demand_velocity` | Commercial (35%) | 0.30 | **0.1050** |
| `star_power` | Commercial (35%) | 0.25 | **0.0875** |
| `asset_readiness` | Commercial (35%) | 0.20 | **0.0700** |
| `buyer_fit` | Commercial (35%) | 0.15 | **0.0525** |
| `budget_fit` | Commercial (35%) | 0.10 | **0.0350** |
| **Sum** | | | **1.0000** |

---

## 5. Stage 5: Strategic Bundle & Slate Optimization Algorithms

### 5.1 Pre-Optimization Hard Gates & Fallbacks

Before slate roles or bundle algorithms are applied, the following filtering occurs:
1. **Talent Graceful Fallback:** If a buyer specifically requests talent ($\mathcal{T}_{\text{brief}} \neq \emptyset$), the engine strictly filters for matches. However, if **zero** candidates match the requested talent *with cleared rights*, the engine **gracefully falls back** to the entire eligible pool to avoid returning an empty slate, appending a disclaimer to the UI.
2. **Near-Duplicate Filtering:** Candidates are deduplicated globally. Additionally, if the vector cosine similarity between any two candidates exceeds $0.95$, the lower-ranked candidate is rejected to ensure semantic variety.

### 5.2 Slate Role Assignment (Greedy Mode)
When `bundle_intent = False`, the engine selects candidates greedily by `FinalScore`:
- **Anchor Title:** $\text{FinalScore} \ge 0.75$ AND $\text{DemandVelocity} \ge 0.70$.
- **Direct Match:** $\text{SemanticScore} \ge 0.60$ AND $\text{GenreScore} \ge 0.80$.
- **Partial Match:** $\text{SemanticScore} \ge 0.40$ AND $\text{GenreScore} \ge 0.01$.
- **Filler / Depth:** Titles providing catalog volume and cost efficiency.

### 5.3 Knapsack Bundle Optimization (Strategic Mode)
When `bundle_intent = True`, maximize total package commercial score subject to aggregate budget and diversity constraints:
$$\max \sum_{j=1}^N x_j \cdot \text{FinalScore}_j$$
Subject to:
1. **Budget Hard Cap:**
   $$\sum_{j=1}^N x_j \cdot P_j \le \text{Budget}_{\text{max}} \quad \text{if budget\_type == HARD\_CAP}$$
2. **Package Size:**
   $$K_{\text{min}} \le \sum_{j=1}^N x_j \le K_{\text{max}} \quad (\text{default: } 3 \le N \le 10)$$
3. **Genre Diversity Constraint:**
   $$\sum_{j \in \text{Genre}_g} x_j \le \lceil 0.50 \cdot N \rceil \quad \forall g$$
4. **Binary Selection:**
   $$x_j \in \{0, 1\}$$
