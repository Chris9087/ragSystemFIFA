# Project 1 Planning: The Unofficial Guide

> Write this document before you write any pipeline code.
> Your spec and architecture diagram are what you'll use to direct AI tools (Claude, Copilot, etc.) to generate your implementation — the more specific they are, the more useful the generated code will be.
> Update the Retrieval Approach and Chunking Strategy sections if you change your approach during implementation.
> Update this file before starting any stretch features.

---

## Domain

<!-- What domain did you choose? Why is this knowledge valuable and hard to find through official channels? -->

I choose to work with the World Cup match day logistics and dining for MetLife Stadium in the New York/New Jersey metro area domain. 
The knowledge is valuable because fans need one place to answer questions about getting to the stadium, getting back home, where to eat, and where supporter hubs are. It is hard to find through official channels because the information is split across MetLife Stadium, NJ TRANSIT, PATH, Port Authority, NYC announcements, and neighborhood-level restaurant guides. MetLife’s own World Cup pages send fans to separate public transportation, parking, and guest-policy pages, while NJ TRANSIT’s World Cup guidance runs through Secaucus Junction and special Meadowlands service.
 NYC’s $26 dining program is also spread across hundreds of participating businesses, so the dining layer changes quickly and is not centralized in one place.

## Documents

<!-- List your specific sources: URLs, subreddit names, forum threads, or file descriptions.
     Aim for at least 10 sources that together cover different subtopics or perspectives within your domain. -->

| # | Source | Description | URL or location |
|---|--------|-------------|-----------------|
| 1 | MetLife Stadium Public Transportation | Official stadium guide to transit options for reaching MetLife | https://www.metlifestadium.com/plan-your-visit/public-transportation/ |
| 2 | NJ TRANSIT Meadowlands Service | NJ TRANSIT main page for Meadowlands rail service | https://www.njtransit.com/meadowlands |
| 3 | MetLife Stadium Guest Policies | Official rules on tickets, wristbands, bag policy, and entry requirements | https://www.metlifestadium.com/plan-your-visit/guest-policies/ |
| 4 | MetLife Stadium A–Z Guide | Alphabetical reference for stadium amenities and event rules | https://www.metlifestadium.com/plan-your-visit/a-z-guide/ |
| 5 | MetLife Stadium Parking Information | Parking lot hours, pricing, and tailgating rules for general events | https://www.metlifestadium.com/plan-your-visit/parking-tailgating/general-event-parking/ |
| 6 | NJ TRANSIT FIFA World Cup 2026 Information | NJ TRANSIT's dedicated World Cup 2026 service and ticketing page | https://www.njtransit.com/fifa2026 |
| 7 | NYC DOT World Cup Transportation Guide | NYC Department of Transportation guide to street closures, transit, and getting around during World Cup 2026 | https://www.nyc.gov/html/dot/html/about/worldcup.shtml |
| 8 | NYC $26 Dining Program Announcement | Mayor's office announcement of the Five Borough $26 World Cup dining program | https://www.nyc.gov/mayors-office/news/2026/05/mayor-mamdani--nyc-tourism--nynj-host-committee-announce-program |
| 9 | Eater New York World Cup Dining Guide | Editorial guide to restaurants and watch spots for World Cup 2026 in NYC/NJ | https://ny.eater.com/dining-out-in-ny/411934/world-cup-2026-nyc-new-jersey-where-to-watch-best-restaurants-guide |
| 10 | NJ Transit World Cup Train Tickets | Official NJ Transit ticketing page for World Cup train service to MetLife Stadium | https://njtworldcup.com/ticket/ |
| 11 | Reddit NYC Community | Community tips, fan reports, and local knowledge from r/nyc | https://www.reddit.com/r/nyc/ |

---

## Chunking Strategy

<!-- How will you split documents into chunks?
     State your chunk size (in tokens or characters), overlap size, and explain why those
     numbers fit the structure of your documents.
     A review-heavy corpus warrants different chunking than a long FAQ. -->

I would use different chunking rules by source type.

**Chunk size:**

**Overlap:**

**Reasoning:**

I would use different chunking rules by source type.

For official policy pages, use 300–450 tokens per chunk with 50–75 tokens overlap. These pages are short and rule-heavy, so slightly larger chunks help keep “ticket + wristband + train” requirements together. For example, a single chunk should be able to contain the whole access rule, not split it across two pieces.

For long guides and articles, use 450–700 tokens per chunk with 80–120 tokens overlap. This works well for restaurant guides and neighborhood writeups because the key information often appears in paragraphs or list entries. The overlap helps when one chunk ends in the middle of a venue description and the next chunk starts with the next neighborhood.

For subreddit posts and forum-style tips, use 120–250 tokens per chunk with 20–40 tokens overlap. These are short, opinion-heavy, and often only one or two useful facts long. Smaller chunks reduce noise and make it easier to retrieve one specific tip without dragging in unrelated comments.

For restaurant program pages, I would chunk one establishment per chunk when possible. That way a query like “cheap pregame food in Harlem” retrieves the restaurant entry directly instead of a giant block of mixed listings.

If chunks are too small, retrieval will miss context like the relationship between Secaucus transfers and the Meadowlands shuttle. If chunks are too large, the retriever will pull in too much unrelated text, and the model will answer with vague summaries instead of the exact rule or restaurant recommendation.

---

## Retrieval Approach

<!-- Which embedding model are you using (e.g., all-MiniLM-L6-v2 via sentence-transformers)?
     How many chunks will you retrieve per query (top-k)?
     If you were deploying this for real users and cost wasn't a constraint, what tradeoffs
     would you weigh in choosing a different embedding model — context length, multilingual
     support, accuracy on domain-specific text, latency? -->



**Embedding model:**
all-MiniLM-L6-v2

**Top-k:**
k = 5 per query

**Production tradeoff reflection:**

For a stronger production setup, I would prefer a multilingual embedding model because this use case will include international fans asking in different languages, plus proper nouns from many countries. I would also consider a reranker because restaurant lists, transit pages, and subreddit tips can look semantically similar even when only one is actually correct.


## Evaluation Plan

<!-- List your 5 test questions with their expected correct answers.
     Questions should be specific enough that you can judge whether the system's response
     is right or wrong. "What are good dining halls?" is too vague.
     "What do students say about wait times at [dining hall name] during lunch?" is testable. -->

| # | Question | Expected answer |
|---|----------|-----------------|
| 1 |What do I need to ride NJ TRANSIT or shuttle to the stadium on World Cup matchdays?| A valid FIFA World Cup match ticket, an NJ TRANSIT ticket bought in the mobile app, and the required matchday wristband; the official page frames this as “No Wristband, No Ride. |

| 2 |What station do fans transfer through to reach Meadowlands service? | Secaucus Junction, then a shuttle train to Meadowlands Rail Station.|

| 3 |When do MetLife parking lots usually open and close for events?|They typically open 5 hours before and close 2 hours after the event ends, though the page notes hours may vary. |

| 4 |What is the NYC $26 World Cup dining program called?”| Five Borough Winners Special or the related $26 for 2026 wording from city coverage. |

| 5 |Name three restaurants mentioned in current coverage of the $26 dining program.| Red Rooster, Naro, Armondo’s, La Baraka|

---

## Anticipated Challenges

<!-- What could go wrong? Name at least two specific risks with reasoning.
     Consider: noisy or inconsistent documents, missing source attribution, off-topic
     retrieval, chunks that split key information across boundaries. -->

1. Two big risks are source freshness and fragmentation. Transit rules, parking details, and restaurant participation can change as match dates approach, and official pages themselves warn that schedules may vary by event. The dining program is also still expanding, so a static restaurant list can go stale quickly.

2. Even if I do a translation of the sources primary in english I think it would give issues to international visitors if they just use the translate option and could lead to wrong directions during matchday. 

---

## Architecture

<!-- Draw a diagram of your pipeline showing the five stages:
     Document Ingestion → Chunking → Embedding + Vector Store → Retrieval → Generation
     Label each stage with the tool or library you're using.
     You can use ASCII art, a Mermaid diagram, or embed a sketch as an image.
     You'll use this diagram as context when prompting AI tools to implement each stage. -->

---

## AI Tool Plan

<!-- For each part of the pipeline below, describe:
     - Which AI tool you plan to use (Claude, Copilot, ChatGPT, etc.)
     - What you'll give it as input (which sections of this planning.md, which requirements)
     - What you expect it to produce
     - How you'll verify the output matches your spec

     I'll give Claude code my Chunking Strategy section and ask it to implement chunk_text()
     with my specified chunk size and overlap.


**Milestone 3 — Ingestion and chunking:**

**Milestone 4 — Embedding and retrieval:**

**Milestone 5 — Generation and interface:**
