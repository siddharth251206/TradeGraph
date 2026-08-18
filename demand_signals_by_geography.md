# Global Demand Signal Map — 29 Geographies 

Complete source-by-source breakdown: how to fetch each signal, what it measures, and regional alternates 

## TIER 1: DIASPORA MARKETS (Strong 5 + historical  presence) 

### **USA & Canada** 

**Population served:** ~50M+ Indian diaspora, 20M+ South Asian total 

#### Search & Intent Signals 

- **Google Trends** (primary): pytrends library, daily granularity, U.S./Canada regional splits 

   - Query: "Mirzapur" "Hindi movies" "Indian cinema" by state/province 

   - Fetches: pytrends.TrendReq() → saves to TimescaleDB daily 

   - Validation: correlates with Netflix Top-10 rankings when visible (Netflix doesn't publish lists but "who watched X" data exists via Nielsen) 

- **YouTube Trending** (secondary): YouTube Data API, category=Films, region=US/CA 

   - Fetch: googleapiclient.discovery.build('youtube', 'v3') + videos.list(chart='trendingVideos') 

   - For Indian-specific: search "Hindi movie trailer" + sort by upload date, track view velocity day-over-day 

   - **Rate limit:** 10K quota/day, ample for ~3000 titles monthly tracking 

#### Consumption/Viewership Signals 

- **Nielsen (paid but accessible via data partnerships):** TV ratings + household streaming data 

   - If  has a Nielsen partnership: pull via their API data feed 

   - If not: purchase monthly ethnic/South Asian panels (expensive but single source of truth in US TV) 

   - **Alternative (free):** TV.com + TVmaze aggregated viewing comments as sentiment proxy 

- **Apple TV/iTunes Charts** (free, scrapeable): Top Films, TV Shows by category/region 

   - Fetch: requests + BeautifulSoup against itunes.apple.com/us/charts 

   - **Important:** Apple charts visible by country, by category (Drama, Action, etc.) 

   - Gives direct rental/purchase signal, not just discovery 

- **Rotten Tomatoes** (free, scrapeable): Critic score, audience score, number of votes 

   - Fetch: Playwright headless browser against rottentomatoes.com/browse/movies_at_home 

   - **Critical:** audience-score velocity (votes per day) is a leading indicator of demand 

   - Track both critic and audience to detect "critics liked it but no one watched" vs "cult hit" 

- **Trakt.tv API** (free tier exists): Watch history, list adds, interest over time 

   - Fetch: trakt Python library, requires free account + API key 

   - Endpoint: /shows/{id}/stats , /movies/{id}/stats → gives watch count, list count, collected count 

   - **Strength:** covers entire watchlist lifecycle (added but not watched = different from completed) 

- **JustWatch Charts** (free, scrapeable): Real-time popularity ranking, 80+ countries broken out 

   - Fetch: Playwright against justwatch.com/us/movies → Top 10 by country filter 

   - Includes which platforms each title streams on (crucial for your market-tier classification) 

#### Social Engagement 

- **Reddit** : PRAW (Python Reddit API Wrapper) + Pushshift archives 

   - Subreddits: r/BollyBlindsNGossip, r/BollyDrama (primary), r/Bollywood, r/movies (when Indian films mentioned) 

   - Fetch: praw.Reddit() posts/comments containing title, track mention velocity, sentiment via textblob 

   - **Archive depth:** Pushshift allows historical search back years (archive.org backups if Pushshift down) 

- **Twitter/X API (v2)** : Hindi content & Bollywood-specific conversations 

   - Free tier: 450K tweets/month, sufficient for tracking 

   - Search: language=hi OR en, contains title name OR "Bollywood" + movie term 

   - Fetch: tweepy library with v2 API 

   - **Geolocation:** Filter by location=USA or Canada 

- **Instagram** : Trailer posts, official accounts, hashtag trending 

   - No official API, but hashtag mention volume is trackable via: 

      - requests against instagram.com, parse JSON in page source for hashtag stats 

      - **Alternative:** instagrapi (unofficial but stable Python wrapper) 

   - Track: #BollywoodTrailer, #HindiFilm, individual film hashtags 

#### Real-Time Engagement Metrics 

- **YouTube trailer view velocity** (already covered in YouTube API): views/day for official trailers 

   - Fetch trailer from official  Studios channel, track views, likes, comments growth 

   - - **Key metric:** comment sentiment via transformers library (DistilBERT for Hindi/English) 

- **Letterboxd** (free, scrapeable): Watched counts, reviews, ratings for films 

   - Fetch: requests + BeautifulSoup against letterboxd.com/films/{title-url} 

   - Gives: total watches, total reviews, rating (1-5), sentiment of recent reviews via text scraping 

   - **Strong signal:** Letterboxd users are film-engaged, reviews are genuine vs bot-driven 

Alternative Income/Wealth Proxy for Willingness-to-Pay 

- **Remittance corridor data** (public, World Bank): 

   - Fetch: World Bank Open Data API /remittance/bilateral/{iso2-code} 

   - India → USA annual remittance flows by state correlate with diaspora spending power 

   - Use as multiplier: market_size × remittance_intensity = estimated content budget ceiling 

### **United Kingdom & Ireland** 

**Population served:** ~1.5M+ Indian diaspora, strong British South Asian audience 

#### Search & Intent 

- **Google Trends UK** : pytrends with region='GB', weekly resolution 

- **BroadbandChoices/Ofcom reports** : Free UK media consumption reports, includes streaming habits 

   - Published annually, gives regional breakdown + demographic (very strong for Tier 1 anchor) 

#### Consumption 

- **Sky/Now TV** : Charts are public but not API-accessible 

   - Workaround: Scrape nowtv.com/browse trending lists daily 

   - Sky+ viewing data is paid (Nielsen equivalent in UK) but worth a partnership inquiry 

- **BARB** (Broadcasters' Audience Research Board): Free public reports available monthly 

   - Fetch: barb.co.uk publishes top programmes weekly, includes "other" category 

   - - Hindi content sometimes visible here when it reaches mainstream 

- **Rotten Tomatoes UK** : Different scoring/audience per region 

   - Fetch: same approach, but rottentomatoes.com/uk (geography matters for audience score) 

#### Social 

- **Reddit UK** : r/BritishProblems, r/casualuk (when Bollywood trending), general r/movies 

- **Twitter UK** : Tracked separately, British South Asians have distinct conversation patterns 

- **TikTok UK** : Rising signal, Indian film clips trend here 

   - No official API, but trending sounds/hashtags are visible via TikTok's Discover page (Playwright scrape) 

### **Australia** 

**Population served:** ~900K South Asian, growing Bollywood audience 

Sources (largely overlap with US/Canada) 

- **Google Trends AU** : Region-specific trends 

- **AACTA** (Australian Academy): Film awards tracking, awards voting as quality signal 

- - **Stan** (local OTT): Charts are scrapeable, shows what's most-watched 

   - Fetch: Playwright against stan.com.au trending page 

#### Social 

- **Reddit Australia** : r/AustralianCinema, r/movies 

- **Instagram Australia** : More TikTok-like engagement, track film clips/reels 

### **Middle East & North Africa (MENA: UAE, Saudi Arabia, Qatar, Kuwait, Bahrain, Oman)** 

**Population served:** ~3M+ South Asian migrant worker population, separate wealthy local audience 

Critical Data Source: **OSN/Shahid Competitive Moat** 

- **OSN (Orbit Showtime Network)** : Major regional OTT, competes directly with 

   - Public trending pages (not API): Playwright scrape osn.com → browse by region/category 

   - Shows what's currently popular regionally (substitute for 5 data if  doesn't have MENA 5 granularity) 

- **Shahid (MBC Group)** : Similarly regional, scrapeable trending 

   - Fetch: Playwright against shahid.mbc.net trending by country (UAE vs Saudi vs others) 

#### Search & Social 

- **Google Trends MENA** : Per-country breakdown (UAE, Saudi, Egypt, etc.) 

   - **Language consideration:** Arabic-language searches matter heavily here 

   - Use pytrends with Arabic keywords: "أفالم ھندیة" (Hindi films), "بولیود" (Bollywood) 

- 

- **Twitter/X MENA** : Huge Bollywood fandom in Gulf, tweet volume is signal 

   - Language: Arabic + English mixed, trending topics in Gulf regions spike around releases 

   - Geo-filter: location=UAE or Saudi Arabia or Egypt 

- **TikTok MENA** : Massive platform, Indian film clips trend here daily 

   - Track hashtags, trending sounds with Indian film music/scenes 

- **Instagram MENA** : Official film accounts, verified pages, fan engagement 

   - Gulf region has large influencer culture around Bollywood 

Broadcast TV (Regional) 

- **MBC/MENA broadcaster data** : Harder to access, but public TV guides show scheduling - Frequency of repeat airings = popularity signal (stations repeat high-demand content) 

Income/Willingness-to-Pay Proxy 

- **Gulf oil prices** : Indirect wealth proxy (when oil is up, Gulf spending on premium content is up) 

   - Fetch: EIA (US Energy Information Administration) public API for Brent crude 

   - Correlation: oil price ↑ → UAE/Saudi discretionary spend ↑ → licensing power ↑ 

## TIER 2: LOCAL-ORIGINAL MARKETS (Growing  originals, FTA 

## presence) 

### **Nigeria** 

**Population served:** 223M, growing OTT but FTA-dominant, fast internet adoption 

#### Critical: Local Platforms (no Western APIs) 

- **NollywoodTV** : Nigerian film/TV streaming, trending pages 

   - Fetch: Playwright scrape, look for regional film rankings 

   - **Strong signal:** When Indian films appear here, demand is real 

- **IrokoTV** : Pan-African OTT, trending by country 

   - Fetch: Playwright against irokotv.com , look for trending page by region 

- 

- **Bein Sports/Local Pay-TV** : DStv presence in Nigeria, DVB-T channels 

- Indirect: Schedule data via guidTV.com → which stations air which content 

#### Search & Social 

- **Google Trends Nigeria** : Heavily mobile-first market 

   - Track: "Bollywood movies" + regional languages if applicable 

   - **Important:** 2G/3G users search shorter queries, signal is noisier but real 

- **Facebook Nigeria** : Dominant platform (WhatsApp close second) 

   - No official API, but **Graph API public pages** allow tracking fan page engagement 

   - Fetch: facebook-sdk → track page likes, post engagement on Indian film fan pages 

   - **Strength:** Nigerian diaspora + local Indians on FB = real engagement signal 

- **Twitter Nigeria** : Growing, entertainment-focused accounts have large followings 

   - Track mentions of Indian actors, film titles 

- **YouTube Nigeria** : Music videos, clips 

   - Fetch: YouTube API, search Nigeria-specific engagement on Indian film content 

- **TikTok Nigeria** : Fastest-growing, short clips of Indian films go viral 

   - Trending sounds/hashtags visible via Discover page 

#### Mobile Data Cost as Access Friction Signal 

- **Speedtest Global Index / Akamai** : Free reports on mobile data speeds and costs 

   - Fetch: Download Nigeria cellular data costs from ITU database (public) 

   - **Signal:** High data cost → lower video streaming → lower demand for OTT originals 

   - Use as adjustment multiplier: if data costs spike, demand estimates should fall 

Local Entertainment Media 

- **Pulse Nigeria / Bellanaija** : Entertainment blogs, social media followings 

   - Scrape articles mentioning Indian films/actors when they appear 

   - Mention count = awareness signal in local press 

### **Kenya** 

**Population served:** 54M,  Duniya launch (2025), FTA + OTT growth 

Critical: 's Own Data (leverage  Duniya launch) 

- **Duniya channel** : First local  presence in Kenya 

   - Internal data: viewership by hour, channel-share vs competitors 

   - **Unique advantage:** This is 's data to use immediately, no external scraping needed 

#### Local Platforms 

- **Showmax** : Dominant OTT in East Africa 

   - Fetch: Playwright scrape trending pages, note Indian content placement 

- **Local FTA** : KBC, NTV, Citizen (Kenya's main broadcasters) 

   - Program guides visible publicly, schedule frequency = demand proxy 

#### Search & Social 

- **Google Trends Kenya** : Keyword: "Indian movies" + Swahili variants 

- **Facebook Kenya** : Large engagement on entertainment 

- **WhatsApp** : Dominant messaging, harder to track but regional sentiment exists in public groups/statuses 

   - **Proxy:** Monitor WhatsApp business accounts if  has presence 

#### Mobile/Internet Access Friction 

- **Kenya Telecom Association** : Reports on data costs, internet penetration 

   - Fetch: Public reports, KRA (Kenya Revenue Authority) telecom statistics 

#### Regional Entertainment Media 

- **Standard Digital Kenya / Nation.co.ke** : Entertainment sections 

   - Mention tracking for Indian films when covered 

### **South Africa** 

**Population served:** 60M, DStv dominant, strong OTT footprint 

#### Platforms 

- **Showmax South Africa** : Leader in region, dedicated Indian content category 

   - Fetch: Playwright, track Indian film/series in trending, popularity over time 

- **DStv/SuperSport** : Dominant pay-TV, program guides public 

   - Schedule and repeat frequency data visible 

#### Search 

- **Google Trends South Africa** : Afrikaans + English keywords 

- **YouTube ZA** : Indian film content engagement 

#### Social 

- **Facebook South Africa** : Large diaspora community 

- **Twitter ZA** : Entertainment-focused accounts 

- **TikTok ZA** : Growing platform 

#### Competitive Landscape 

- **Primedia/Omni Media** : South African media companies' streaming presence 

   - Track what they're licensing from India as competitive signal 

## TIER 3: PURE-LICENSING / NO-PRESENCE MARKETS 

### **Russia & CIS (Russia, Ukraine, Kazakhstan)** 

**Population served:** Russia 144M (no  presence), cold-start market 

#### Critical Constraint: Western platforms are restricted/degraded 

- **Google** , **YouTube** : Degraded or blocked (Yandex is dominant) 

- **Facebook/Twitter** : Blocked or restricted 

#### Primary Data Sources: Yandex Ecosystem 

- **Yandex Wordstat** (search signal): Yandex is 60%+ market share in Russia 

   - Fetch: Selenium/Playwright against wordstat.yandex.com 

   - Search: "Болливудские фильмы" (Bollywood films) + title names 

   - **Returns:** search volume, geography breakdown, seasonality 

   - Historical data: Some tools like yandex-kassa aggregators provide historical trends 

- **Yandex Metrics** : If  films' trailers hosted on Yandex-friendly CDNs 

   - Fetch: Pixel tracking / custom analytics 

#### Platform: Kinopoisk (Russian IMDb equivalent) 

- **Kinopoisk.ru** : Dominant film database + ratings in Russia 

   - Fetch: Playwright scrape kinopoisk.ru 

   - Data: Rating (similar to IMDb), number of raters (engagement), user reviews 

   - **How to identify Indian films:** Search "Индийское кино" (Indian cinema), track new entries 

   - Vote velocity = interest proxy 

#### Social: VK (VKontakte) 

- **VK.com** : Russia's dominant social network 

   - Fetch: VK API for public communities/pages mentioning Indian films 

   - vk-api Python library: Pull posts, comments, shares from VK communities dedicated to Bollywood 

   - Keyword search: "Болливуд", "индийское кино" 

#### OTT Platforms 

- **Kion** (MTS-owned): Major Russian OTT 

   - Fetch: Playwright scrape trending pages (publicly visible) 

- 

   - **Wink** : Rostelecom's platform 

      - Fetch: Playwright scrape trending 

- 

   - **Okko** : Another major Russian OTT 

      - Fetch: Trending pages 

- **Start** (Sber's platform): Newer but growing 

      - Fetch: Trending pages 

#### Indirect Signals 

- **Russian torrent tracker mentions** : Difficult to crawl ethically, but mention volume in forums indicates demand 

- **Alternative:** Track Reddit r/russia, r/piracy mentions of Indian film torrenting as indirect demand signal 

#### Analog Market Transfer Source 

- **CIS countries (Kazakhstan, Belarus, Uzbekistan)** : Similar cultural proximity to Russia, sometimes have more visible data 

   - Treat as transfer-learning source domain 

### **Latin America (Brazil, Mexico, Colombia, Argentina, Chile)** 

**Population served:** ~650M, growing OTT, strong telenovela + film culture 

#### Regional OTT Platforms 

- **Globoplay** (Brazil dominant): Streaming charts 

   - Fetch: Playwright scrape trending, Indian content placement 

- 

   - **Claro Video** : Pan-LatAm streaming service 

      - Fetch: Trending pages by country 

- **NetflixLatAm** : Netflix charts visible per country (use JustWatch as proxy) 

      - Fetch: JustWatch trending breakdown for each LatAm country 

#### Search 

- **Google Trends LatAm** : Per-country breakdown 

   - Search terms: "Películas hindúes" (Hindi films), "Bollywood", actors' names 

   - - Language: Spanish primary, Portuguese (Brazil) 

- **Mercado Libre** (pan-LatAm): E-commerce, but physical media sales indicate demand 

   - Fetch: mercadolibre API, search for "películas bollywood" → sales volume, price trends 

   - **Insight:** People still buy DVDs in LatAm, physical demand ≠ streaming demand but correlated 

#### Social 

- **Facebook LatAm** : Huge engagement on entertainment pages 

   - Spanish-language fan pages for Indian cinema 

   - Fetch: Graph API, track engagement on Bollywood pages 

- **Twitter LatAm** : Spanish-language Bollywood fandom growing 

   - Geo-target: location=Mexico or Brazil or Colombia 

- **YouTube LatAm** : Trailer views, comment sentiment 

   - Spanish-language content creators discussing Indian films (growing niche) 

- **TikTok LatAm** : Fastest-growing, Indian film clips go viral 

   - Spanish-language hashtags: #BollyBrasil #BollywoodMexico 

#### Entertainment Media 

- **Telenovela databases** (TVMaze, etc.): Historical data on what types of stories LatAm prefers 

   - Use to build genre-transfer model (melodrama/family drama in Indian films = telenovela-like → should transfer well) 

#### Income Proxy 

- **IMF purchasing power parity (PPP) data** : Gives real spending power by country 

   - Use to adjust price bands: if Brazil has 1/3 US PPP, expected price should be ~1/3 too 

### **Southeast Asia (Indonesia, Vietnam, Thailand, Philippines)** 

**Population served:** ~700M, mobile-first, growing OTT, diverse platforms 

#### Regional/Local OTT 

- **iQiyi** (Chinese-owned, active in SEA): Trending by country 

   - Fetch: Playwright scrape iQiyi regional pages 

- 

- **Vidio** (Indonesia dominant): Indonesian OTT 

   - Fetch: Trending pages, Indian film placement 

- **WeTV** : Regional streaming service 

   - Fetch: Trending pages 

- **Local platforms** : Country-specific (Netflix Indonesia, etc.) 

#### Search 

- **Google Trends SEA** : Per-country granularity 

   - Keywords: "Film India" (Indonesia), "Phim Ấn Độ" (Vietnam), regional language variants 

- **Baidu Trends** (if targeting China-adjacent): Regional keyword interest 

#### Social 

- **Facebook** : Dominant in all SEA countries 

   - Large fan communities for Bollywood content 

- **TikTok / Douyin** (if China): Massive platform, Indian film clips trend 

   - Trending sounds/hashtags trackable 

- **YouTube** : Strong signal, India-adjacent markets have high viewership 

- **Local platforms** : Twitter equivalents, Instagram, LinkedIn (LinkedIn surprisingly influential in Singapore/Malaysia for professional audiences) 

#### Mobile Data Cost 

- **ITU reports** : SEA has cheapest data in world, highest video consumption 

   - Use as positive multiplier: low friction = higher demand estimates 

#### Streaming Behavior Proxy 

- **Twitch Asia** : Gamers stream Indian film clips, discuss content 

   - Mentions = awareness signal 

### **China & East Asia (if expanding)** 

**Note:** Separate ecosystem, but if relevant: 

#### Platform Reality 

- **YouTube, Google** : Blocked, irrelevant 

- **Douyin, Kuaishou** : Dominant short-form video 

   - Hard to scrape without VPN, requires China-based infrastructure 

- **iQiyi, WeChat** : Primary entertainment consumption 

   - **Workaround:** Monitor Chinese entertainment blogs, Reddit r/China discussions about Indian films 

#### Search 

- **Baidu Trends** : Chinese search interest 

- **WeChat Moments** : Harder to track, but sentiment analysis possible on public posts 

## UNIVERSAL/CROSS-GEOGRAPHY SOURCES (Any Country) 

### **IMDb/TMDB (Universal)** 

- **TMDB API** : Free tier, worldwide coverage 

   - Fetch: tmdb Python library 

   - Provides: popularity score (0-100), vote count, vote average, revenue (when available), budget 

   - **Key metric:** popularity is real-time, updated daily, TMDB's proprietary engagement score 

   - Apply per-country if regional data available 

- **IMDb** : Non-commercial datasets (daily TSV downloads) 

   - Fetch: imdb library, download datasets 

   - Provides: ratings, number of votes, episode data for series 

   - **Age of rating matters:** newly-rated content = active audience 

### **Box Office / Theatrical Performance (Global)** 

- **Box Office Mojo** : North America theatrical revenue 

   - Fetch: Scrape or use API if available 

   - Daily/weekend breakdowns for India, US, Canada films 

- **Ormax Media** : India-specific, Indian OTT reports (paid but some public benchmarks) 

   - Fetch: Scrape public reports when published 

- **Global Box Office Websites** : 

   - the-numbers.com : Worldwide box office data 

   - worldwide-box-office.com : International breakdowns 

### **Music Streaming Correlation (Spotify, Apple Music, YouTube Music)** 

- **Spotify API** : Public endpoints for artist data, trending playlists 

   - Fetch: spotipy Python library 

   - Data: Soundtrack streams by country, playlist adds, listener demographics 

   - **Strong signal:** Indian film music charts = leading indicator of film demand 2-4 weeks later 

- **YouTube Music Charts** : Public trending data by region 

   - Fetch: Scrape music.youtube.com regional charts 

- **Apple Music** : Charts visible, scrapeable 

   - Regional breakdown available 

### **Awards & Critical Recognition** 

- **IMDb Pro** : Pay-to-play but includes awards tracking 

   - **Alternative:** Scrape public awards sites (Oscar, BAFTA, Golden Globes) 

   - Nomination/win = quality signal, impacts downstream demand 

- **Rotten Tomatoes** : Critic scores (aggregated), audience scores 

   - Fetch: Scrape as described earlier 

## REAL-TIME MONITORING & AGGREGATION STRATEGY 

### **Fetch Schedule (per signal type)** 

Hourly (most time-sensitive): 

- YouTube trending 

- Twitter/X trending 

- TikTok trending sounds 

- OTT platform trending pages (JustWatch, OSN, Shahid, local equivalents) 

Daily: 

- Google Trends (new data daily) 

- Wikipedia pageviews 

- Reddit mention tracking 

- Letterboxd vote counts 

- IMDb vote counts 

- Kinopoisk ratings 

- Spotify/Apple Music charts 

##### Weekly: 

- Box office data (weekend aggregates) 

- TV ratings (BARC, Nielsen, BARB) 

- Magazine/media mentions (trade publications) 

- Ormax Media reports (when published) 

Monthly: 

- Awards tracking 

- Paid subscriber metrics (if accessible via partnerships) 

- Broadcast schedule reviews 

### **Storage Pattern** 

All signals → TimescaleDB hypertable partitioned by source / geography / date 

- One row per (title_id, geography, date, source, metric_name, value) 

- Enables: cross-source comparison, backfill, anomaly detection, per-source confidence weighting 

### **Confidence Weighting per Signal Type** 

|**Signal Type**|**Confidence for**<br>**Tier 1**|**Tier 2**|**Tier 3**|**Notes**|
|---|---|---|---|---|
|OTT trending<br>(real platforms)|85%|70%|60%|Real<br>consumption,<br>strongest signal|
|Search<br>(Google/Yandex)|75%|65%|50%|Leading<br>indicator,<br>affected by title<br>ambiguity|
|Social<br>(Twitter/Reddit)|70%|60%|45%|Engagement ≠<br>consumption,<br>but directional|
|Ratings/Reviews<br>(IMDb/TMDB)|80%|70%|55%|Quality proxy,<br>lags actual<br>viewership|
|Box office<br>(theatrical)|85%|60%|30%|Strong where<br>available,<br>India-specific<br>strong,<br>international thin|



|**Signal Type**|**Confidence for**<br>**Tier 1**|**Tier 2**|**Tier 3**|**Notes**|
|---|---|---|---|---|
|Music streaming|65%|55%|40%|Leading<br>indicator, not<br>deterministic|
|TV ratings|90%|70%|0%|Gold standard<br>where available<br>(India BARC)|
|Remittance/inco<br>me data|60%|50%|50%|Willingness-to-p<br>ay proxy only,<br>not demand|



## EXAMPLE: REAL-TIME PIPELINE FOR A SINGLE TITLE ACROSS ALL 29 GEOGRAPHIES 

Title: "Jawan" (2023 Shah Rukh Khan film) Release: Sept 7, 2023 

### **Day 0 (Pre-release, Aug 20)** 

- YouTube trailer drops → fetch YouTube API: views, likes, comments, trending status for US/IN/UAE/UK 

- Twitter/X goes live: @iamnagarjun promotional tweets, track retweets/likes/replies 

- Google Trends: "Jawan" keyword interest spikes in US/IN/UAE/UK 

- Spotify: Soundtrack album drops, fetch Spotify API for track streams by region 

### **Day 1 (Release day, Sept 7)** 

- Box office (India theatrical): Fetch ormax/box office mojo for opening day India 

- YouTube: Trailer view velocity accelerates 

- OTT platforms check: JustWatch, OSN, Shahid showing where it will be available 

- Reddit: r/Bollywood, r/BollyBlindsNGossip, r/movies all see "Jawan" threads 

- Twitter: Real-time trending #Jawan by geography 

### **Day 3 (Weekend, Sept 9-10)** 

- Box office India: Weekend gross collected 

- IMDb/TMDB: Ratings begin accumulating, vote count rises 

- Letterboxd: Users logging watches, reviews beginning 

- YouTube: Unofficial clip compilations trending 

- Search interest (Google Trends): Peaks for India, rises in US/UAE/UK 

- Music streams: Soundtrack hits peak concurrent listeners in India 

### **Day 14 (Two weeks)** 

- OTT licensing negotiation: Use all accumulated signals to price: 

   - India exclusive SVOD: ₹85 Cr (based on box office trajectory, BARC if available, YouTube/Twitter/search velocity) 

   - UAE/MENA non-exclusive: ₹12 Cr (based on OSN/Shahid data, YouTube UAE trending, Twitter MENA) 

   - US/Canada: ₹28 Cr (based on Nielsen (if available), YouTube US views, Letterboxd US ratings, Reddit engagement) 

   - Russia: ₹4-8 Cr range (wide band: based on Yandex Wordstat + Kinopoisk + analog transfer from Poland/CIS) 

   - Nigeria: ₹0.8 Cr (based on YouTube Nigeria views + local platform trending if available) 

### **Month 2 onwards** 

- All signals continue feeding TimescaleDB 

- Every 2 weeks: retrain hedonic + GBT on accumulated deal outcomes 

- Tier 3 markets with real deals → upgrade confidence, narrow bands 

## PRACTICAL BUILD CHECKLIST FOR YOUR 3-GEOGRAPHY DEMO 

### **India (Tier 1 — full ground truth)** 

- Google Trends (pytrends) 

- YouTube API (official trailers, India channel) 

- Wikipedia pageviews API 

- IMDb/TMDB API 

- Ormax Media (manual scrape or API if available) 

- BARC TV ratings (if partnership exists) 

- 5 internal subscriber data ('s own asset) 

- Box office data (Box Office India website scrape) 

- Letterboxd scrape 

- Spotify API (soundtrack) 

- Twitter India trending (v2 API) 

##### Reddit (PRAW) 

### **UK (Tier 1 — strong secondary)** 

- Google Trends UK 

- YouTube API (UK region) 

- BARB (manual download) 

- Rotten Tomatoes UK 

- Trakt.tv API 

- Sky/Now TV trending (scrape) 

- Reddit UK 

- Twitter UK 

- Letterboxd UK region 

### **Russia (Tier 3 — cold start)** 

- Yandex Wordstat (Selenium scrape) 

- Kinopoisk (Playwright scrape) 

- VK API (public pages) 

- Kion/Wink/Okko trending (Playwright scrape) 

- YouTube (degraded, but some signal) 

- Analog market transfer from Poland/CIS 

- Conformal prediction for wide band 

## THE MOAT YOU BUILD 

This isn't a better algorithm than Parrot. It's: 

1. **Complete source coverage** across 29 geographies, no blind spots 

2. **Tier-aware confidence** that knows which markets are fully-lit vs thin-data 

3. **Automated daily refresh** of all signals into one schema 

4. **Proprietary calibration** from 's actual deal history against all these signals 

5. **Closed-loop learning** where every new deal retrains the model across all 29 markets 

Parrot charges $200K because they did this engineering work across Hollywood. You're doing it for Bollywood globally, and the data advantage compounds. 

