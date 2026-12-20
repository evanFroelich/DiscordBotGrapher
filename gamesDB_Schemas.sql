CREATE TABLE if not exists Scores (
	"GuildID"	INTEGER,
	"UserID"	INTEGER,
	"Category"	TEXT,
	"Difficulty"	INTEGER,
	"Num_Correct"	INTEGER,
	"Num_Incorrect"	INTEGER,
	PRIMARY KEY("UserID","Category","Difficulty","GuildID")
);

CREATE TABLE if not exists QuestionList (
	"ID"	INTEGER,
	"Type"	TEXT,
	"Difficulty"	INTEGER,
	"Question"	TEXT,
	"Answers"	TEXT,
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE if not exists ActiveQuestions (
	"MessageID"	INTEGER,
	"RespondedUserID"	INTEGER,
	PRIMARY KEY("MessageID","RespondedUserID")
);

CREATE TABLE if not exists FeatureTimers (
	"GuildID"	INTEGER NOT NULL UNIQUE,
	"LastBonusPipTime"	TEXT NOT NULL DEFAULT (datetime('now')),
	"LastBonusPipMessage"	INTEGER,
	"LastRandomQuestionTime"	TEXT NOT NULL DEFAULT (datetime('now')),
	"LastRandomQuestionMessage"	INTEGER,
	PRIMARY KEY("GuildID")
);

CREATE TABLE if not exists GamblingUserStats (
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"LifetimeEarnings"	INTEGER NOT NULL DEFAULT 0,
	"CurrentBalance"	INTEGER NOT NULL DEFAULT 0,
	"TipsGiven"	INTEGER NOT NULL DEFAULT 0,
	"CoinFlipWins"	INTEGER NOT NULL DEFAULT 0,
	"CoinFlipEarnings"	INTEGER NOT NULL DEFAULT 0,
	"CoinFlipDoubleWins"	INTEGER NOT NULL DEFAULT 0,
	"LastDailyQuestionTime"	TEXT,
	"QuestionsAnsweredToday"	INTEGER NOT NULL DEFAULT 0,
	"QuestionsAnsweredTodayCorrect"	INTEGER NOT NULL DEFAULT 0,
	"LastRandomQuestionTime"	TEXT,
	"AuctionHouseWinnings"	INTEGER NOT NULL DEFAULT 0,
	"AuctionHouseLosses"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("GuildID","UserID")
);

CREATE TABLE if not exists GamblingUnlockConditions (
	"GuildID"	INTEGER,
	"Game1Condition1"	INTEGER NOT NULL DEFAULT 500,
	"Game1Condition2"	INTEGER NOT NULL DEFAULT 15,
	"Game1Condition3"	INTEGER NOT NULL DEFAULT 1,
	"Game2Condition1"	INTEGER NOT NULL DEFAULT 2000,
	"Game2Condition2"	INTEGER NOT NULL DEFAULT 500,
	"Game2Condition3"	INTEGER NOT NULL DEFAULT 3,
	PRIMARY KEY("GuildID")
);

CREATE TABLE if not exists GoofsGaffs (
	"GuildID"	INTEGER NOT NULL,
	"FlagHorse"	INTEGER NOT NULL DEFAULT 1,
	"HorseChance"	REAL NOT NULL DEFAULT .25,
	"FlagPing"	INTEGER NOT NULL DEFAULT 1,
	"FlagMarathon"	INTEGER NOT NULL DEFAULT 1,
	"MarathonChance"	REAL NOT NULL DEFAULT .001,
	"FlagCat"	INTEGER NOT NULL DEFAULT 1,
	"CatChance"	REAL NOT NULL DEFAULT .05,
	"FlagTwitterAlt"	INTEGER NOT NULL DEFAULT 1,
	"TwitterAltChance"	REAL NOT NULL DEFAULT .1,
	PRIMARY KEY("GuildID")
);

CREATE TABLE if not exists ServerSettings (
	"GuildID"	INTEGER NOT NULL,
	"NumQuestionsPerDay"	INTEGER NOT NULL DEFAULT 2,
	"QuestionTimeout"	INTEGER NOT NULL DEFAULT 15,
	"PipChance"	REAL NOT NULL DEFAULT 0.2,
	"QuestionChance"	REAL NOT NULL DEFAULT 0.1,
	"FlagShameChannel"	INTEGER NOT NULL DEFAULT 0,
	"ShameChannel"	INTEGER,
	"FlagIgnoredChannels"	INTEGER NOT NULL DEFAULT 0,
	"IgnoredChannels"	TEXT,
	"FlagGoofsGaffs"	INTEGER NOT NULL DEFAULT 1,
	PRIMARY KEY("GuildID")
);

CREATE TABLE if not exists CoinFlipLeaderboard (
	"UserID"	INTEGER NOT NULL,
	"CurrentStreak"	INTEGER NOT NULL DEFAULT 0,
	"LastFlip"	TEXT NOT NULL DEFAULT (datetime('now')),
	PRIMARY KEY("UserID")
);

CREATE TABLE if not exists GamblingGamesUnlocked (
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"Game1"	INTEGER NOT NULL DEFAULT 0,
	"Game2"	INTEGER NOT NULL DEFAULT 0,
	"Game3"	INTEGER NOT NULL DEFAULT 0,
	"Game4"	INTEGER NOT NULL DEFAULT 0,
	"Game5"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("GuildID","UserID")
);

CREATE TABLE if not exists StoryProgression (
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"Story1"	INTEGER NOT NULL DEFAULT 0,
	"Story2"	INTEGER NOT NULL DEFAULT 0,
	"Story3"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("GuildID","UserID")
);

CREATE TABLE if not exists LLMEvaluations (
	"ID"	INTEGER NOT NULL UNIQUE,
	"Question"	TEXT NOT NULL,
	"GivenAnswer"	TEXT NOT NULL,
	"UserAnswer"	TEXT NOT NULL,
	"LLMResponse"	TEXT NOT NULL,
	"ClassicResponse"	TEXT NOT NULL,
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE if not exists TriviaEventLog (
	"GuildID"	TEXT,
	"UserID"	TEXT,
	"TimeStamp"	TEXT NOT NULL DEFAULT (datetime('now')),
	"DailyOrRandom"	TEXT,
	"QuestionType"	TEXT,
	"QuestionDifficulty"	INTEGER,
	"QuestionText"	TEXT,
	"QuestionAnswers"	TEXT,
	"UserAnswer"	TEXT,
	"ClassicDecision"	INTEGER,
	"LLMDecision"	INTEGER,
	"LLMText"	TEXT,
	"CurrentQuestionsAnsweredToday"	INTEGER,
	"CurrentQuestionsAnsweredTodayCorrect"	INTEGER
);

CREATE TABLE if not exists DailyGamblingTotals (
	"Date"	TEXT NOT NULL,
	"GuildID"	INTEGER NOT NULL,
	"Category"	TEXT NOT NULL,
	"Funds"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("Date","Category","GuildID")
);

CREATE TABLE if not exists NewsFeed (
	"ID"	INTEGER NOT NULL UNIQUE,
	"Date"	TEXT NOT NULL DEFAULT (date('now', 'localtime')),
	"Headline"	TEXT NOT NULL DEFAULT 'N/A',
	"Notes"	TEXT NOT NULL DEFAULT 'N/A',
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE if not exists UserStats (
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"PingTimestamp"	TEXT NOT NULL DEFAULT (date('now', '-1 day', 'localtime')),
	"PingPongCount"	INTEGER NOT NULL DEFAULT 0,
	"PingKongCount"	INTEGER NOT NULL DEFAULT 0,
	"PingSongCount"	INTEGER NOT NULL DEFAULT 0,
	"PingDongCount"	INTEGER NOT NULL DEFAULT 0,
	"PingLongCount"	INTEGER NOT NULL DEFAULT 0,
	"PingGoldStarCount"	INTEGER NOT NULL DEFAULT 0,
	"HorseTimestamp"	TEXT NOT NULL DEFAULT (date('now', '-1 day', 'localtime')),
	"HorseHitCount"	INTEGER NOT NULL DEFAULT 0,
	"HorseMissCount"	INTEGER NOT NULL DEFAULT 0,
	"CatTimestamp"	TEXT NOT NULL DEFAULT (date('now', '-1 day', 'localtime')),
	"CatHitCount"	INTEGER NOT NULL DEFAULT 0,
	"CatMissCount"	INTEGER NOT NULL DEFAULT 0,
	"MarathonTimestamp"	TEXT NOT NULL DEFAULT (date('now', '-1 day', 'localtime')),
	"MarathonHitCount"	INTEGER NOT NULL DEFAULT 0,
	"MarathonMissCount"	INTEGER NOT NULL DEFAULT 0,
	"TwitterAltTimestamp"	TEXT NOT NULL DEFAULT (date('now', '-1 day', 'localtime')),
	"TwitterAltHitCount"	INTEGER NOT NULL DEFAULT 0,
	"TwitterAltMissCount"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("GuildID","UserID")
);

CREATE TABLE if not exists QuestionRetries (
	"GuildID"	INTEGER NOT NULL,
	"D1Retry"	INTEGER NOT NULL DEFAULT 0,
	"D2Retry"	INTEGER NOT NULL DEFAULT 0,
	"D3Retry"	INTEGER NOT NULL DEFAULT 1,
	"D4Retry"	INTEGER NOT NULL DEFAULT 1,
	"D5Retry"	INTEGER NOT NULL DEFAULT 2,
	PRIMARY KEY("GuildID")
);

CREATE TABLE if not exists CommandLog (
	"ID"	INTEGER NOT NULL UNIQUE,
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"Timestamp"	TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
	"CommandName"	TEXT NOT NULL,
	"CommandParameters"	TEXT,
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE  if not exists ActiveTrivia (
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"MessageID"	INTEGER NOT NULL,
	"QuestionID"	INTEGER NOT NULL,
	"QuestionType"	TEXT NOT NULL,
	"QuestionDifficulty"	INTEGER NOT NULL,
	"QuestionText"	TEXT NOT NULL,
	"Timestamp"	TEXT DEFAULT (datetime('now', 'localtime')),
	PRIMARY KEY("GuildID","UserID","MessageID")
);

CREATE TABLE if not exists AuctionHousePrize (
	"Date"	TEXT,
	"Zone"	TEXT,
	"TotalAmount"	INTEGER,
	"PercentAuctioned"	REAL,
	"AmountAuctioned"	INTEGER,
	"CurrentPrice"	INTEGER NOT NULL DEFAULT 0,
	"CurrentBidderGuildID"	INTEGER NOT NULL DEFAULT 122123044582981632,
	"CurrentBidderUserID"	INTEGER NOT NULL DEFAULT 100344687029665792,
	"FinalBidderGuildID"	INTEGER,
	"FinalBidderUserID"	INTEGER,
	"HasBeenClaimed"	INTEGER NOT NULL DEFAULT 0,
	"HasBeenCleared"	INTEGER NOT NULL DEFAULT 0,
	"HasRollOver"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("Date","Zone")
);

CREATE TABLE if not exists Wiki (
	"CommandName"	TEXT NOT NULL,
	"CommandGroup"	TEXT,
	"CommandDescription"	TEXT,
	"ListOrder"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("CommandName")
);

CREATE TABLE if not exists ActiveSteals (
	"GuildID"	INTEGER NOT NULL,
	"ChannelID"	INTEGER NOT NULL,
	"MessageID"	INTEGER NOT NULL,
	"Timestamp"	TEXT DEFAULT (datetime('now', 'localtime')),
	PRIMARY KEY("MessageID")
);

CREATE TABLE if not exists PassPhraseMasterList (
	"ID"	INTEGER NOT NULL UNIQUE,
	"Phrase"	TEXT,
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE if not exists UserCasinoPassPhrases (
	"UserID"	INTEGER NOT NULL,
	"GuildID"	INTEGER NOT NULL,
	"Phrase"	TEXT,
	PRIMARY KEY("UserID","GuildID")
);

CREATE TABLE  if not exists AchievementDefinitions (
	"ID"	INTEGER NOT NULL UNIQUE,
	"Name"	TEXT,
	"Description"	TEXT,
	"TriggerType"	TEXT,
	"Value"	INTEGER,
	"FlavorText"	TEXT,
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE if not exists UserAchievements (
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"AchievementID"	INTEGER NOT NULL,
	"Timestamp"	INTEGER NOT NULL DEFAULT (datetime('now', 'localtime')),
	PRIMARY KEY("GuildID","UserID","AchievementID")
);

CREATE TABLE if not exists ShadowListQueue (
	"ID"	INTEGER NOT NULL UNIQUE,
	"Question"	TEXT,
	"GivenAnswer"	TEXT,
	"UserAnswer"	TEXT,
	"LLMResponse"	TEXT,
	"ShadowAnswers"	TEXT,
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE if not exists PlayerSkill (
    "GuildID"              TEXT NOT NULL,
    "UserID"               TEXT NOT NULL,
    "Mu"                   REAL NOT NULL DEFAULT 25.0,
    "Sigma"                REAL NOT NULL DEFAULT 20.0,
    "LastPlayed"           TEXT,
    "GamesPlayed"          INTEGER NOT NULL DEFAULT 0,
    "WinCount"             INTEGER NOT NULL DEFAULT 0,
    "LossCount"            INTEGER NOT NULL DEFAULT 0,
    "ProvisionalGames"     INTEGER NOT NULL DEFAULT 10,
    "Rank"                 REAL NOT NULL DEFAULT 1,
    "SeasonalGamesPlayed"  INTEGER NOT NULL DEFAULT 0,
    "SeasonalWinCount"     INTEGER NOT NULL DEFAULT 0,
    "SeasonalLossCount"    INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY ("GuildID", "UserID")
);

CREATE TABLE if not exists LiveRankedDiceMatches (
    "ID"             INTEGER PRIMARY KEY AUTOINCREMENT,
    "GuildID"        INTEGER NOT NULL,
	"ChannelID"      INTEGER NOT NULL,
    "MessageID"      INTEGER NOT NULL,
    "TimeInitiated"  TEXT DEFAULT (datetime('now', 'localtime')),
    "GameState"      INTEGER DEFAULT 0
);

CREATE TABLE if not exists LiveRankedDicePlayers (
    "ID"        INTEGER PRIMARY KEY AUTOINCREMENT,
    "MatchID"   INTEGER NOT NULL,
    "UserID"    INTEGER NOT NULL,
    "Modifier"  TEXT,
    "JoinedAt"  TEXT DEFAULT (datetime('now', 'localtime')),
	"RollResult" INTEGER,
	"FinalPosition" INTEGER,
	"StartingSkillMu" REAL,
	"StartingSkillSigma" REAL,
	"StartingRank" REAL,
	"EndSkillMu" REAL,
	"EndSkillSigma" REAL,
	"EndRank" REAL,
    FOREIGN KEY ("MatchID") REFERENCES LiveRankedDiceMatches("ID")
);

CREATE TABLE if not exists RankedDiceGlobals (
	"Name"	TEXT NOT NULL,
	"Mu"	REAL NOT NULL,
	"Sigma"	REAL NOT NULL,
	"Beta"	REAL NOT NULL,
	"Tau"	REAL NOT NULL,
	"SubDiamondBoostWin"	REAL NOT NULL,
	"SubDiamondBoostLose"	REAL NOT NULL,
	"HeartBoostWin"	REAL NOT NULL,
	"HeartBoostLose"	REAL NOT NULL,
	PRIMARY KEY("Name")
);

CREATE TABLE if not exists RankedDiceStatsLastMatch (
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"MatchID"	INTEGER,
	PRIMARY KEY("GuildID","UserID")
);

CREATE TABLE if not exists DiscorDokuRawTotals (
	"ID"	INTEGER NOT NULL UNIQUE,
	"Date"	TEXT NOT NULL DEFAULT (date('now', 'localtime')),
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"MessageCount"	INTEGER NOT NULL DEFAULT 0,
	"AttachmentCount"	INTEGER NOT NULL DEFAULT 0,
	"LinkCount"	INTEGER NOT NULL DEFAULT 0,
	"ReactionCount"	INTEGER NOT NULL DEFAULT 0,
	"PingCount"	INTEGER NOT NULL DEFAULT 0,
	"MentionCount"	INTEGER NOT NULL DEFAULT 0,
	PRIMARY KEY("ID" AUTOINCREMENT)
);

CREATE TABLE if not exists DiscorDokuRawChannels (
	"ID"	INTEGER NOT NULL,
	"Type"	TEXT NOT NULL,
	"ChannelID"	INTEGER NOT NULL,
	"Count"	INTEGER,
	PRIMARY KEY("ChannelID","Type","ID")
);

CREATE TABLE IF NOT EXISTS P2P_Pokemon (
    "ID"          INTEGER PRIMARY KEY,
	"PokeID"	INTEGER,
    "DexNumber"  INTEGER NOT NULL,
    "Name"        TEXT    NOT NULL,        -- NULL = base form
	"Type1" TEXT NOT NULL,
	"Type2" TEXT,
	"ImageCount" INTEGER NOT NULL DEFAULT -1, --negative is unfinished for now. 
    UNIQUE (Name)
);

CREATE TABLE IF NOT EXISTS P2P_Connectors (
    "ID"      INTEGER PRIMARY KEY,
    "Type"    TEXT NOT NULL CHECK (type IN (
                'trainer', 'route', 'type', 'baby',
                'evolution family', 'regional variant', 'generation', 'regional dex region', 'mega evolution', 'first partner', 'paradox variant', 'gigantamax')),
	"Name"    TEXT NOT NULL,                  -- sub type of connection. like type = trainer, name = cynthia
	"Variant" TEXT NOT NULL DEFAULT '', --a JSON LIST subtype of name, uses abbreviations from the games table. name = cynthia, Variant = B,W for her team in black and white if they are the same team across both games. if a variant is shared across multiple games then all games would fill out the json list like B,W
	"ConnectionList" TEXT, --JSON list of the ids of the pokemon that share this connection
	"ImageCount"	INTEGER NOT NULL DEFAULT -1,
	"Visibility"	INTEGER NOT NULL DEFAULT 1,
    UNIQUE (Name, Type, Variant)
);

CREATE TABLE IF NOT EXISTS P2P_Games (
    "ID"            INTEGER PRIMARY KEY,
	"Name"          TEXT NOT NULL,            -- 'Diamond / Pearl'
    "Abbreviation"  TEXT NOT NULL UNIQUE,     -- 'DP', 'Pt', 'B2W2'
    "Generation"    INTEGER NOT NULL,
    "SortOrder"    INTEGER NOT NULL          -- keeps annotations in release order
);

CREATE TABLE IF NOT EXISTS P2P_PathTracker (
    "ID"         INTEGER PRIMARY KEY,
    "UserID"     INTEGER NOT NULL,
	"GuildID"	 INTEGER NOT NULL,
	"Difficulty" INTEGER NOT NULL,
	"LifelinesAvaliable"	TEXT, --JSON list of IDs for which non core connections are avaliable
	"LifelineUsesLeft"		INTEGER NOT NULL DEFAULT 0,
    "StartID"    INTEGER NOT NULL REFERENCES P2P_Pokemon("ID"),
    "TargetID"   INTEGER NOT NULL REFERENCES P2P_Pokemon("ID"),
    "StartedAt"  TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
    "FinishedAt" TEXT,                 -- NULL = abandoned or in progress
    "StepCount"  INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS P2P_ConnectorInfo (
	"ID"		INTEGER PRIMARY KEY,
	"Name"		TEXT NOT NULL,
	"Tier"		INTEGER NOT NULL, --0=core, 1=lifeline, 2=bonus
	"SortOrder"	INTEGER
);
	
CREATE TABLE IF NOT EXISTS P2P_DailyMasterList (
	"ID"		INTEGER PRIMARY KEY,
	"Date"		TEXT NOT NULL DEFAULT (date('now', 'localtime')),
	"Difficulty" INTEGER NOT NULL DEFAULT 0,
	"Lifelines"	TEXT, --json list of ids of the lifelines that are avaliable to the player
	"LifelineUses"	INTEGER NOT NULL DEFAULT -1, --number of total lifeline uses. -1 is infinite
	"StartID"	INTEGER,
	"TargetID"	INTEGER,
	"ShortestSteps"	INTEGER,
	"ShortestRoute"	TEXT,
	"ShortestRouteStepCounts"	TEXT,
	"GameStatus"	TEXT NOT NULL DEFAULT "Open"
);

CREATE TABLE IF NOT EXISTS P2P_StepTracker (
    "ID"          INTEGER PRIMARY KEY,
    "GameID"      INTEGER NOT NULL REFERENCES P2P_PathTracker("ID"),
    "StepNumber"  INTEGER NOT NULL,
    "FromID"      INTEGER NOT NULL REFERENCES P2P_Pokemon("ID"),
    "ConnectorID" INTEGER NOT NULL REFERENCES P2P_Connectors("ID"),
    "ToID"        INTEGER NOT NULL REFERENCES P2P_Pokemon("ID"),
    UNIQUE ("GameID", "StepNumber")
);

CREATE TABLE IF NOT EXISTS P2P_DailyLeaderboards (
	"ID"			INTEGER PRIMARY KEY,
	"GuildID"		INTEGER NOT NULL,
	"UserID"		INTEGER NOT NULL,
	"Date"			TEXT NOT NULL DEFAULT (date('now', 'localtime')),
	"Difficulty"	INTEGER NOT NULL,
	"TotalScore"	INTEGER NOT NULL,
	"ParScore"		INTEGER NOT NULL,
	"UniquenessScore"	INTEGER NOT NULL,
	"Rank"			INTEGER NOT NULL
);
	
CREATE TABLE IF NOT EXISTS P2P_DexEntries (
	"ID"		INTEGER PRIMARY KEY,
	"GuildID"	INTEGER NOT NULL,
	"UserID"	INTEGER NOT NULL,
	"PathID"	INTEGER NOT NULL,
	"PCSwitch"	TEXT NOT NULL, --text either Poke or Connector
	"EntityID"	INTEGER NOT NULL,
	"Timestamp"	TEXT NOT NULL DEFAULT (datetime('now', 'localtime')),
	"IsShiny"	INTEGER NOT NULL DEFAULT 0,
	"ShinyIndex"	INTEGER NOT NULL DEFAULT -1, --the index of the image for the specific shiny
	"PathComplete"	INTEGER NOT NULL DEFAULT 0
);
	
CREATE TABLE IF NOT EXISTS P2P_DexSettings (
	"ID"		INTEGER PRIMARY KEY,
	"Mode"		TEXT NOT NULL, --normal, event, christmas, etc
	"D1DexEntries"	INTEGER NOT NULL,
	"D2DexEntries"	INTEGER NOT NULL,
	"D3DexEntries"	INTEGER NOT NULL,
	"D4DexEntries"	INTEGER NOT NULL
);

CREATE TABLE IF NOT EXISTS P2P_Globals (
	"ID"	INTEGER PRIMARY KEY,
	"CurrentDexMode"	TEXT NOT NULL
);
	
CREATE TABLE IF NOT EXISTS P2P_HelpInfo (
	"ID"		INTEGER PRIMARY KEY,
	"Category"	TEXT,
	"Content"	TEXT
);
	
	
	

CREATE INDEX IF NOT EXISTS idx_steps_edge ON P2P_StepTracker("FromID", "ConnectorID", "ToID");


CREATE VIEW IF NOT EXISTS "P2P_DexStatsView" AS SELECT 
	d.GuildID,
	d.UserID,

    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'pokemon' THEN p.Name END) AS PokemonCount,
    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'connectors' THEN c.Name END) AS ConnectorCount,


    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'pokemon' 
        AND date(d.Timestamp) = date('now', 'localtime') THEN p.Name END) AS PokemonToday,
    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'connectors' 
        AND date(d.Timestamp) = date('now', 'localtime') THEN c.Name END) AS ConnectorsToday,


    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'pokemon' 
        AND d.Timestamp >= datetime('now', 'localtime', '-7 days') THEN p.Name END) AS PokemonWeek,
    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'connectors' 
        AND d.Timestamp >= datetime('now', 'localtime', '-7 days') THEN c.Name END) AS ConnectorsWeek,


    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'pokemon' 
        AND d.Timestamp >= datetime('now', 'localtime', '-30 days') THEN p.Name END) AS PokemonMonth,
    COUNT(DISTINCT CASE WHEN LOWER(d.PCSwitch) = 'connectors' 
        AND d.Timestamp >= datetime('now', 'localtime', '-30 days') THEN c.Name END) AS ConnectorsMonth

FROM P2P_DexEntries d
LEFT JOIN P2P_Pokemon p 
    ON LOWER(d.PCSwitch) = 'pokemon' AND d.EntityID = p.ID
LEFT JOIN P2P_Connectors c 
    ON LOWER(d.PCSwitch) = 'connectors' AND d.EntityID = c.ID
WHERE d.PathComplete = 1 
GROUP BY d.GuildID, d.UserID;


CREATE VIEW if not exists GamblingUnlockMetricsView AS
SELECT
    GuildID,
    UserID,
    LifetimeEarnings AS Game1Condition1,
    TipsGiven AS Game1Condition2,
    QuestionsAnsweredTodayCorrect AS Game1Condition3,
    LifetimeEarnings AS Game2Condition1,
    CoinFlipEarnings AS Game2Condition2,
    CoinFlipDoubleWins AS Game2Condition3
FROM GamblingUserStats;

CREATE VIEW IF NOT EXISTS ProvisionalMatchFilter AS
SELECT
    UserID,
    GuildID,
    group_concat(MatchID, ',') AS ProvisionalMatchIDs
FROM (
    SELECT
        ps.UserID,
        ps.GuildID,
        m.ID AS MatchID,
        ROW_NUMBER() OVER (
            PARTITION BY ps.UserID, ps.GuildID
            ORDER BY m.TimeInitiated ASC
        ) AS rn
    FROM PlayerSkill ps
    JOIN LiveRankedDicePlayers p
        ON p.UserID = ps.UserID
    JOIN LiveRankedDiceMatches m
        ON m.ID = p.MatchID
       AND m.GuildID = ps.GuildID
    WHERE ps.ProvisionalGames = 0
)
WHERE rn <= 10
GROUP BY UserID, GuildID;


CREATE VIEW if not exists QuestionTypesView AS
SELECT 
    Type,
    Difficulty,
    COUNT(*) AS QuestionCount
FROM QuestionList
GROUP BY Type, Difficulty
ORDER BY Type, Difficulty;

CREATE VIEW if not exists UserStatsGeneralView AS WITH
Trivia AS (
    SELECT GuildID, UserID, SUM(Num_Correct) AS TotalCorrect,
        SUM(Num_Incorrect) AS TotalIncorrect,
        SUM(Num_Correct + Num_Incorrect) AS TriviaCount
    FROM Scores
	WHERE Category != 'bonus'
    GROUP BY GuildID, UserID
),
Gambling AS (
    SELECT GuildID, UserID, LifetimeEarnings, CurrentBalance, TipsGiven,
           CoinFlipWins, CoinFlipEarnings, CoinFlipDoubleWins
    FROM GamblingUserStats
),
CoinFlips AS (
    SELECT UserID, CurrentStreak, LastFlip, TimesFlipped
    FROM CoinFlipLeaderboard
    GROUP BY UserID
),
Commands AS (
    SELECT GuildID, UserID, COUNT(*) AS TotalCommands
    FROM CommandLog
    GROUP BY GuildID, UserID
),
Achievements AS (
    SELECT
        GuildID,
        UserID,
        SUM(CASE WHEN NumAs = 5 AND RowsInCategory = 5 THEN 1 ELSE 0 END) AS CountAllAs,
        SUM(CASE WHEN NumFs = 5 AND RowsInCategory = 5 THEN 1 ELSE 0 END) AS CountAllFs,
        SUM(CASE 
                WHEN RowsInCategory = 5
                 AND NumAs = 1
                 AND NumBs = 1
                 AND NumCs = 1
                 AND NumDs = 1
                 AND NumFs = 1 
                THEN 1 
                ELSE 0 
            END) AS CountRainbow
    FROM SubjectGradeSpreadView
    GROUP BY GuildID, UserID
)
SELECT
    t.GuildID,
    t.UserID,
    t.TriviaCount,
    g.LifetimeEarnings,
    g.CurrentBalance,
    g.TipsGiven,
    g.CoinFlipWins,
    g.CoinFlipEarnings,
    g.CoinFlipDoubleWins,
    c.CurrentStreak,
    c.LastFlip,
    c.TimesFlipped,
    cmd.TotalCommands,
	a.CountAllAs,
	a.CountAllFs,
	a.CountRainbow
FROM Trivia t
LEFT JOIN Gambling g
    ON t.GuildID = g.GuildID AND t.UserID = g.UserID
LEFT JOIN CoinFlips c
    ON t.UserID = c.UserID
LEFT JOIN Commands cmd
    ON t.GuildID = cmd.GuildID AND t.UserID = cmd.UserID
LEFT JOIN Achievements a 
	ON t.GuildID = a.GuildID and t.UserID = a.UserID;

CREATE VIEW if not exists DynamicAchievementScoresView AS SELECT
    ad.ID AS AchievementID,
    COUNT(ua.UserID) AS Earners,

    round(-1 * (150.0 / (1 + 2 * exp(-0.1 * COUNT(ua.UserID)))) + 170, 0) AS Score
FROM AchievementDefinitions ad
LEFT JOIN UserAchievements ua ON ad.ID = ua.AchievementID
GROUP BY ad.ID, ua.GuildID;

CREATE VIEW if not exists UserAchievementScoresView AS SELECT
    ua.GuildID,
    ua.UserID,
    SUM(ascore.Score) AS TotalScore
FROM UserAchievements ua
JOIN DynamicAchievementScoresView ascore
    ON ua.AchievementID = ascore.AchievementID
GROUP BY ua.GuildID, ua.UserID;

CREATE VIEW if not exists GradesPerScoreView AS
SELECT 
    GuildID,
    UserID,
    Category,
    Difficulty,
    Num_Correct,
    Num_Incorrect,
    CASE 
        WHEN Num_Correct + Num_Incorrect = 0 THEN 'F'           -- no answers = F
        WHEN 1.0 * Num_Correct / (Num_Correct + Num_Incorrect) >= 0.9 THEN 'A'
        WHEN 1.0 * Num_Correct / (Num_Correct + Num_Incorrect) >= 0.8 THEN 'B'
        WHEN 1.0 * Num_Correct / (Num_Correct + Num_Incorrect) >= 0.7 THEN 'C'
        WHEN 1.0 * Num_Correct / (Num_Correct + Num_Incorrect) >= 0.6 THEN 'D'
        ELSE 'F'
    END AS Grade
FROM Scores WHERE Category!="bonus";

CREATE VIEW if not exists GradeTotalsView AS
SELECT
    GuildID,
    UserID,
    SUM(CASE WHEN Grade = 'A' THEN 1 ELSE 0 END) AS Total_As,
    SUM(CASE WHEN Grade = 'B' THEN 1 ELSE 0 END) AS Total_Bs,
    SUM(CASE WHEN Grade = 'C' THEN 1 ELSE 0 END) AS Total_Cs,
    SUM(CASE WHEN Grade = 'D' THEN 1 ELSE 0 END) AS Total_Ds,
    SUM(CASE WHEN Grade = 'F' THEN 1 ELSE 0 END) AS Total_Fs
FROM GradesPerScoreView
GROUP BY GuildID, UserID;

CREATE VIEW if not exists SubjectGradeSpreadView AS
SELECT
    GuildID,
    UserID,
    Category,
    COUNT(*) AS RowsInCategory,
    SUM(CASE WHEN Grade = 'A' THEN 1 ELSE 0 END) AS NumAs,
	SUM(CASE WHEN Grade = 'B' THEN 1 ELSE 0 END) AS NumBs,
	SUM(CASE WHEN Grade = 'C' THEN 1 ELSE 0 END) AS NumCs,
	SUM(CASE WHEN Grade = 'D' THEN 1 ELSE 0 END) AS NumDs,
	SUM(CASE WHEN Grade = 'F' THEN 1 ELSE 0 END) AS NumFs
FROM GradesPerScoreView
GROUP BY GuildID, UserID, Category;

CREATE VIEW if not exists RankedDiceStatsLifetimeView AS


SELECT
	m.GuildID,
    a.UserID,
    
    -- Hearts
    SUM(CASE WHEN a.Modifier = 'heart' AND a.EndSkillMu > a.StartingSkillMu THEN 1 ELSE 0 END) AS WinsHeart,
    SUM(CASE WHEN a.Modifier = 'heart' AND a.EndSkillMu < a.StartingSkillMu THEN 1 ELSE 0 END) AS LossesHeart,
    CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'heart' THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'heart' AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'heart' THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRHeart,

    -- Clubs
    SUM(CASE WHEN a.Modifier = 'club' AND a.EndSkillMu > a.StartingSkillMu THEN 1 ELSE 0 END) AS WinsClub,
    SUM(CASE WHEN a.Modifier = 'club' AND a.EndSkillMu < a.StartingSkillMu THEN 1 ELSE 0 END) AS LossesClub,
    CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'club' THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'club' AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'club' THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRClub,

    -- Diamonds
    SUM(CASE WHEN a.Modifier = 'diamond' AND a.EndSkillMu > a.StartingSkillMu THEN 1 ELSE 0 END) AS WinsDiamond,
    SUM(CASE WHEN a.Modifier = 'diamond' AND a.EndSkillMu < a.StartingSkillMu THEN 1 ELSE 0 END) AS LossesDiamond,
    CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'diamond' THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'diamond' AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'diamond' THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRDiamond,

    -- Spades
    SUM(CASE WHEN a.Modifier = 'spade' AND a.EndSkillMu > a.StartingSkillMu THEN 1 ELSE 0 END) AS WinsSpade,
    SUM(CASE WHEN a.Modifier = 'spade' AND a.EndSkillMu < a.StartingSkillMu THEN 1 ELSE 0 END) AS LossesSpade,
    CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'spade' THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'spade' AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'spade' THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRSpade,
	SUM(Case when a.FinalPosition = 1 and a.Modifier = 'heart' then 1 else 0 end) as FirstPlaceFinishesHeart,
	SUM(Case when a.FinalPosition = 1 and a.Modifier = 'diamond' then 1 else 0 end) as FirstPlaceFinishesDiamond,
	SUM(Case when a.FinalPosition = 1 and a.Modifier = 'spade' then 1 else 0 end) as FirstPlaceFinishesSpade,
	SUM(Case when a.FinalPosition = 1 and a.Modifier = 'club' then 1 else 0 end) as FirstPlaceFinishesClub,
	SUM(CASE WHEN a.EndSkillMu > a.StartingSkillMu and a.StartingRank > 40 THEN 1 ELSE 0 END) AS D20Wins,
	SUM(CASE WHEN a.Modifier = 'spade' AND a.EndSkillMu > a.StartingSkillMu and a.StartingRank > 40 THEN 1 ELSE 0 END) AS D20SpadeWins,
	SUM(CASE WHEN a.Modifier = 'diamond' AND a.EndSkillMu > a.StartingSkillMu and a.StartingRank > 40 THEN 1 ELSE 0 END) AS D20DiamondWins,
	SUM(CASE WHEN a.Modifier = 'heart' AND a.EndSkillMu > a.StartingSkillMu and a.StartingRank > 40 THEN 1 ELSE 0 END) AS D20HeartWins,
	SUM(CASE WHEN a.Modifier = 'club' AND a.EndSkillMu > a.StartingSkillMu and a.StartingRank > 40 THEN 1 ELSE 0 END) AS D20ClubWins,
	SUM(CASE WHEN a.Modifier = 'spade' AND a.RollResult = 25 THEN 1 ELSE 0 END) AS PerfectRollSpade,
	SUM(CASE WHEN a.Modifier = 'diamond' AND a.RollResult = 20 THEN 1 ELSE 0 END) AS PerfectRollDiamond,
	SUM(CASE WHEN a.Modifier = 'heart' AND a.RollResult = 20 THEN 1 ELSE 0 END) AS PerfectRollHeart,
	SUM(CASE WHEN a.Modifier = 'club' AND a.RollResult = 25 THEN 1 ELSE 0 END) AS PerfectRollClub,
	SUM(CASE WHEN a.Modifier = 'spade' AND a.RollResult = 6 THEN 1 ELSE 0 END) AS MinRollSpade,
	SUM(CASE WHEN a.Modifier = 'diamond' AND a.RollResult = 1 THEN 1 ELSE 0 END) AS MinRollDiamond,
	SUM(CASE WHEN a.Modifier = 'heart' AND a.RollResult = 1 THEN 1 ELSE 0 END) AS MinRollHeart,
	SUM(CASE WHEN a.Modifier = 'club' AND a.RollResult = 6 THEN 1 ELSE 0 END) AS MinRollClub,
	
	SUM(
        CASE WHEN pcount.LobbySize = 2 AND a.EndSkillMu > a.StartingSkillMu
        THEN 1 ELSE 0 END
    ) AS Wins1v1,

    -- Small Lobby Wins (3–4 players)
    SUM(
        CASE WHEN pcount.LobbySize BETWEEN 3 AND 4
             AND a.EndSkillMu > a.StartingSkillMu
        THEN 1 ELSE 0 END
    ) AS WinsSmallLobby,

    -- Large Lobby Wins (5+ players)
    SUM(
        CASE WHEN pcount.LobbySize >= 5
             AND a.EndSkillMu > a.StartingSkillMu
        THEN 1 ELSE 0 END
    ) AS WinsLargeLobby,
	SUM(CASE WHEN pcount.LobbySize=2 and a.FinalPosition = 1 THEN 1 ELSE 0 END) AS FirstPlaceFinishes1v1,
	SUM(CASE WHEN pcount.LobbySize<5 and pcount.LobbySize>2 and a.FinalPosition = 1 THEN 1 ELSE 0 END) AS FirstPlaceFinishesSmallLobby,
	SUM(CASE WHEN pcount.LobbySize>=5 and a.FinalPosition = 1 THEN 1 ELSE 0 END) AS FirstPlaceFinishesLargeLobby,
	SUM(CASE WHEN a.Modifier = 'spade' THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'spade' THEN 1 ELSE 0 END) AS AveragePositionSpade,
	SUM(CASE WHEN a.Modifier = 'diamond' THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'diamond' THEN 1 ELSE 0 END) AS AveragePositionDiamond,
	SUM(CASE WHEN a.Modifier = 'heart' THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'heart' THEN 1 ELSE 0 END) AS AveragePositionHeart,
	SUM(CASE WHEN a.Modifier = 'club' THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'club' THEN 1 ELSE 0 END) AS AveragePositionClub,
	SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize = 2 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize = 2 THEN 1 ELSE 0 END) AS AveragePosition1v1Spade,
	SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize = 2 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize = 2 THEN 1 ELSE 0 END) AS AveragePosition1v1Diamond,
	SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize = 2 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize = 2 THEN 1 ELSE 0 END) AS AveragePosition1v1Heart,
	SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize = 2 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize = 2 THEN 1 ELSE 0 END) AS AveragePosition1v1Club,
	SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 ELSE 0 END) AS AveragePositionSmallLobbySpade,
	SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 ELSE 0 END) AS AveragePositionSmallLobbyDiamond,
	SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 ELSE 0 END) AS AveragePositionSmallLobbyHeart,
	SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 ELSE 0 END) AS AveragePositionSmallLobbyClub,
	SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize >= 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize >= 5 THEN 1 ELSE 0 END) AS AveragePositionLargeLobbySpade,
	SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize >= 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize >= 5 THEN 1 ELSE 0 END) AS AveragePositionLargeLobbyDiamond,
	SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize >= 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize >= 5 THEN 1 ELSE 0 END) AS AveragePositionLargeLobbyHeart,
	SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize >= 5 THEN a.FinalPosition ELSE 0 END) / SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize >= 5 THEN 1 ELSE 0 END) AS AveragePositionLargeLobbyClub,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize = 2 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize = 2 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize = 2 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WR1v1Heart,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize = 2 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize = 2 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize = 2 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WR1v1Club,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize = 2 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize = 2 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize = 2 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WR1v1Diamond,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize = 2 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize = 2 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize = 2 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WR1v1Spade,
	--
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize > 2 and pcount.LobbySize < 5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRSmallLobbyHeart,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize > 2 and pcount.LobbySize < 5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRSmallLobbyClub,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize > 2 and pcount.LobbySize < 5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRSmallLobbyDiamond,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize > 2 and pcount.LobbySize < 5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize > 2 and pcount.LobbySize < 5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize  > 2 and pcount.LobbySize < 5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRSmallLobbySpade,
	--
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize >=5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize >=5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'heart' and pcount.LobbySize >=5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRLargeLobbyHeart,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize >=5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize >=5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'club' and pcount.LobbySize >=5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRLargeLobbyClub,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize >=5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize >=5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'diamond' and pcount.LobbySize >=5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRLargeLobbyDiamond,
	CASE 
        WHEN SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize >=5 THEN 1 END) = 0 THEN NULL
        ELSE (
            CAST(SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize >=5 AND a.EndSkillMu > a.StartingSkillMu THEN 1 END) AS FLOAT)
            / CAST(SUM(CASE WHEN a.Modifier = 'spade' and pcount.LobbySize >=5 THEN 1 END) AS FLOAT)
        ) * 100
    END AS WRLargeLobbySpade



FROM LiveRankedDicePlayers a
INNER JOIN LiveRankedDiceMatches m
    ON a.MatchID = m.ID
	
INNER JOIN (
    SELECT MatchID, COUNT(*) AS LobbySize
    FROM LiveRankedDicePlayers
    GROUP BY MatchID
) AS pcount
    ON pcount.MatchID = a.MatchID
GROUP BY a.UserID, m.GuildID;

CREATE TRIGGER if not exists trg_LLMEvaluations_to_ShadowListQueue
AFTER INSERT ON LLMEvaluations
BEGIN
    INSERT INTO ShadowListQueue (Question, GivenAnswer, UserAnswer, LLMResponse, ShadowAnswers)
    SELECT
        NEW.Question,
        ql.Answers,     
        NEW.UserAnswer,
        NEW.LLMResponse,
		ql.ShadowAnswers
    FROM QuestionList ql
    WHERE ql.ID = NEW.QuestionID;
END;
