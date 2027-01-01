import discord
import sqlite3
import os
#import time
from discord.ext import tasks, commands
from discord.utils import get
import random
from datetime import datetime, timedelta, time
import asyncio
import logging
import re
import asyncio
import zoneinfo
import json

from Helpers.Helpers import award_points, checkIgnoredChannels, smrtGame, achievementTrigger, achievement_leaderboard_generator, delete_later, rank_number_to_rank_name, load_graph, load_tiers, Rules, make_daily_row, bfs, analyze, describe
import context
from cogs.Trivia import questionSpawner, QuestionStealButton


MIN_PLAYERS_FOR_UNIQUENESS = 2     # below this, nobody is penalized
MAX_STEPS = 6


def uniqueness_penalty(steps, step_players, total_players):
    """0-99 points. steps = this game's step keys, step_players = {step key: set of UserIDs who took it}."""
    if total_players < MIN_PLAYERS_FOR_UNIQUENESS or not steps:
        return 0
    # per step: share of the OTHER players who also took it (0 = unique, 1 = everyone)
    pops = [(len(step_players[k]) - 1) / (total_players - 1) for k in steps]
    return round(99 * sum(pops) / len(pops))

def build_step_stats(cursor, difficulty):
    """Step popularity across ALL servers for today's puzzle at this difficulty."""
    where = '''p.Difficulty = ? AND p.FinishedAt IS NOT NULL
               AND date(p.StartedAt) = date('now', 'localtime')'''     # keep identical to your per-guild query
    cursor.execute(f'''SELECT s.GameID, s.FromID, s.ToID, c.Type, c.Name, p.UserID
                       FROM P2P_StepTracker s
                       JOIN P2P_PathTracker p ON p.ID = s.GameID
                       JOIN P2P_Connectors c ON c.ID = s.ConnectorID
                       WHERE {where}''', (difficulty,))
    step_players, game_steps = {}, {}
    for r in cursor.fetchall():
        key = (r['FromID'], r['Type'], r['Name'], r['ToID'])
        game_steps.setdefault(r['GameID'], []).append(key)
        step_players.setdefault(key, set()).add(r['UserID'])
    cursor.execute(f'''SELECT COUNT(DISTINCT p.UserID) AS n FROM P2P_PathTracker p WHERE {where}''', (difficulty,))
    return step_players, game_steps, cursor.fetchone()['n']

def add_ranks(results):
    """results: tuples already sorted by score, high to low. Equal scores share a rank (1, 2, 2, 4)."""
    ranked, last_score, last_rank = [], None, 0
    for pos, r in enumerate(results, start=1):
        if r[1] != last_score:
            last_rank, last_score = pos, r[1]
        ranked.append((*r, last_rank))
    return ranked

@tasks.loop(time=time(hour=23, minute=50, second=0, tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")))
#@tasks.loop(hours=1)
async def daily_poke2poke_leaderboard():
    print("Running daily_poke2poke_leaderboard task")
    games_conn=sqlite3.connect("games.db",timeout=10)
    games_conn.row_factory = sqlite3.Row
    games_curs=games_conn.cursor()
    games_curs.execute('''UPDATE P2P_DailyMasterList SET GameStatus = "Closed" WHERE Date = date('now', 'localtime')''')
    games_conn.commit()
    games_curs.execute('''SELECT GuildID, FlagShameChannel, ShameChannel from ServerSettings''')
    guilds=games_curs.fetchall()
    games_curs.execute('''SELECT ID, Difficulty, ShortestSteps FROM P2P_DailyMasterList WHERE Date = date('now', 'localtime')''')
    masterList = games_curs.fetchall()
    games_curs.execute('''SELECT ID, Difficulty, ShortestSteps FROM P2P_DailyMasterList WHERE Date = date('now', 'localtime')''')
    masterList = games_curs.fetchall()
    global_stats = {m['Difficulty']: build_step_stats(games_curs, m['Difficulty']) for m in masterList}
    for guildID in guilds:
        if guildID["GuildID"] not in [guild.id for guild in client.guilds]:
            continue
        if guildID["FlagShameChannel"]==1 and guildID["ShameChannel"]:
            
            
            easyMatchResults=[]
            mediumMatchResults=[]
            hardMatchResults=[]
            for masterRow in masterList:
                stepsParNumber = masterRow['ShortestSteps']
                #games_curs.execute('''SELECT ID, UserID, Difficulty, StepCount, FinishedAt FROM P2P_PathTracker WHERE GuildID = ? AND date(StartedAt) = date('now', 'localtime') and Difficulty = ? order by StepCount desc''', (guildID["GuildID"], masterRow['Difficulty']))
                #matchResults = games_curs.fetchall()
                games_curs.execute('''SELECT ID, UserID, Difficulty, StepCount, FinishedAt, GuildID
                      FROM P2P_PathTracker
                      WHERE date(StartedAt) = date('now', 'localtime') AND Difficulty = ?
                      ORDER BY StepCount DESC''', (masterRow['Difficulty'],))
                allResults = games_curs.fetchall()
                guild = client.get_guild(int(guildID["GuildID"]))
                matchResults, seen = [], set()
                for r in allResults:
                    uid = int(r['UserID'])
                    if uid in seen:                      # one entry per player, even if they played in two servers
                        continue
                    if guild is None or guild.get_member(uid) is None:
                        continue                         # not in this server, so skip
                    seen.add(uid)
                    matchResults.append(r)
                # pass 1: which players took each step (finished games only)
                step_players, game_steps, total_players = global_stats[masterRow['Difficulty']]

                # pass 2: score each game
                for matchRow in matchResults:
                    if not matchRow['FinishedAt']:
                        parScore, uniqScore, matchScore = 0, 0, 0
                    else:
                        base = max(100, 1000 - 100*(int(matchRow['StepCount']) - stepsParNumber))
                        penalty = uniqueness_penalty(game_steps.get(matchRow['ID'], []), step_players, total_players)
                        parScore = base - 100
                        uniqScore = 100 - penalty
                        matchScore = parScore + uniqScore
                    result = (matchRow['UserID'], matchScore, parScore, uniqScore)
                    if masterRow['Difficulty'] == 1:
                        easyMatchResults.append(result)
                    elif masterRow['Difficulty'] == 2:
                        mediumMatchResults.append(result)
                    elif masterRow['Difficulty'] == 3:
                        hardMatchResults.append(result)
            dailyMatchScoreEmbed=discord.Embed(title=f"Daily Match Scores for: {datetime.now().date()} ", description="", color=0x00ff00)
            #sort the 3 match results lists by score in descending order
            easyMatchResults.sort(key=lambda x: x[1], reverse=True)
            mediumMatchResults.sort(key=lambda x: x[1], reverse=True)
            hardMatchResults.sort(key=lambda x: x[1], reverse=True)
            for difficulty, results in ((1, easyMatchResults), (2, mediumMatchResults), (3, hardMatchResults)):
                for userID, score, parScore, uniqScore, rank in add_ranks(results):
                    games_curs.execute('''INSERT OR REPLACE INTO P2P_DailyLeaderboards
                    (GuildID, UserID, Difficulty, TotalScore, ParScore, UniquenessScore, Rank)
                    VALUES (?, ?, ?, ?, ?, ?, ?)''',
                    (guildID["GuildID"], userID, difficulty, score, parScore, uniqScore, rank))
            games_conn.commit()
            #check if there are no results for a difficulty and if none, omit the add field all together
            if easyMatchResults != []:
                dailyMatchScoreEmbed.add_field(name="Easy", value="\n".join([f"<@{r[0]}>: {r[1]}" for r in easyMatchResults]), inline=False)
            if mediumMatchResults != []:
                dailyMatchScoreEmbed.add_field(name="Medium", value="\n".join([f"<@{r[0]}>: {r[1]}" for r in mediumMatchResults]), inline=False)
            if hardMatchResults != []:
                dailyMatchScoreEmbed.add_field(name="Hard", value="\n".join([f"<@{r[0]}>: {r[1]}" for r in hardMatchResults]), inline=False)
            if guildID["FlagShameChannel"]==1 and guildID["ShameChannel"] and (easyMatchResults != [] or mediumMatchResults != [] or hardMatchResults != []):
                print(f"\nSending daily match score embed to shame channel {guildID['ShameChannel']}\n")
                channel = client.get_channel(guildID["ShameChannel"])
                await channel.send(embed=dailyMatchScoreEmbed, allowed_mentions=discord.AllowedMentions.none())
            
@tasks.loop(time=time(hour=0, minute=5, second=0, tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")))
async def create_daily_p2p_matches():
    print(f"Creating daily P2P matches for {datetime.now().date()}")
    p2c, members = load_graph()
    tiers = load_tiers()
    lifeline_names = {cid: name for name, (cid, tier) in tiers.items() if tier == 1}
    #db = sqlite3.connect("games.db")
    gamesDB_conn = sqlite3.connect("games.db")
    gamesDB_curs = gamesDB_conn.cursor()

    names = dict((row[0], row[1]) for row in gamesDB_curs.execute('SELECT "PokeID", "Name" FROM P2P_Pokemon'))
    #gamesDB_conn.close()
    

    #a, b = random.sample(list(p2c), 2)
    #print(f"{names[a]} -> {names[b]}\n")
    for difficulty in range(4):
        if difficulty == 0:
            continue
        escape=0
        while escape == 0:
            a, b = random.sample(list(p2c), 2)
            gamesDB_curs.execute('''SELECT
                COUNT(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM json_each(c.ConnectionList) j WHERE j.value = ?)
                                    THEN c.Type || '|' || c.Name END) AS count_a,
                COUNT(DISTINCT CASE WHEN EXISTS (SELECT 1 FROM json_each(c.ConnectionList) j WHERE j.value = ?)
                                  THEN c.Type || '|' || c.Name END) AS count_b
                FROM P2P_Connectors c
                JOIN P2P_ConnectorInfo ci ON LOWER(ci.Name) = LOWER(c.Type)
                WHERE ci.Tier = 0 and c.Visibility = 1''', (a, b))
            firstOrderConnections = gamesDB_curs.fetchone()
            #print(f"{names[a]} -> {names[b]}")
            row = make_daily_row(difficulty, tiers, start=a, target=b)
            baseClearRow = make_daily_row(3, tiers, start=a, target=b)
            rules = Rules(row, tiers)
            baseClearRules = Rules(baseClearRow, tiers)
            avail = [lifeline_names[i] for i in json.loads(row["Lifelines"])]
            uses = "unlimited" if rules.infinite else rules.budget
            #check if shortest_steps is none
            analysis = analyze(a, b, p2c, members, rules, max_steps=MAX_STEPS)
            baseClearAnalysis = analyze(a, b, p2c, members, baseClearRules, max_steps=MAX_STEPS)
            if difficulty == 0:#doesnt exist
                if analysis["shortest_steps"] is not None:
                    escape = 1
            elif difficulty == 1:
                if baseClearAnalysis["shortest_steps"] is not None and baseClearAnalysis["shortest_steps"] < 3 and baseClearAnalysis["shortest_steps"] > 1 and analysis["shortest_steps"] >= baseClearAnalysis["shortest_steps"] and baseClearAnalysis["routes_by_steps"][2] >= 5 and int(firstOrderConnections[0]) >= 3 and int(firstOrderConnections[1]) >= 3:
                    escape = 1
            elif difficulty == 2:
                if baseClearAnalysis["shortest_steps"] is not None and baseClearAnalysis["shortest_steps"] < 5 and baseClearAnalysis["shortest_steps"] > 1 and analysis["shortest_steps"] >= baseClearAnalysis["shortest_steps"] and int(firstOrderConnections[0]) >= 3 and int(firstOrderConnections[1]) >= 3:
                    escape = 1
            elif difficulty == 3:
                if analysis["shortest_steps"] is not None and analysis["shortest_steps"] > 3:
                    escape = 1
            if escape == 1:
                print(f"{names[a]} -> {names[b]}")
                print(f"Difficulty {difficulty}: lifelines {avail}, uses: {uses}, shortest_steps: {analysis['shortest_steps']}")
                print(describe(analysis, names, rules))
                print()
                #insert into database
                gamesDB_curs.execute('''INSERT INTO P2P_DailyMasterList ("Difficulty", "Lifelines", "LifelineUses", "StartID", "TargetID", "ShortestSteps", "ShortestRoute", "ShortestRouteStepCounts") 
                                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', (difficulty, json.dumps([cid for cid, name in lifeline_names.items() if name in avail]), uses, a, b, analysis["shortest_steps"], json.dumps(analysis["shortest_route"]), json.dumps(analysis["routes_by_steps"])))
                gamesDB_conn.commit()
    gamesDB_conn.close()

@tasks.loop(time=time(hour=23, minute=55, second=0, tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")))
async def daily_question_leaderboard():
    games_conn=sqlite3.connect("games.db",timeout=10)
    games_curs=games_conn.cursor()
    games_curs.execute('''SELECT GuildID, FlagShameChannel, ShameChannel from ServerSettings''')
    guilds=games_curs.fetchall()
    for guildID in guilds:
        #check if the guild is invalid or if the guild is not in the bot's guilds
        if guildID[0] not in [guild.id for guild in client.guilds]:
            continue
        if guildID[1]==1 and guildID[2]:
            games_curs.execute('''SELECT UserID, QuestionsAnsweredTodayCorrect FROM GamblingUserStats WHERE GuildID = ? and (date(LastDailyQuestionTime) = date('now', 'localtime') OR date(LastRandomQuestionTime) = date('now', 'localtime')) order by QuestionsAnsweredTodayCorrect desc''', (guildID[0],))
            leaderboardResults = games_curs.fetchall()
            todaysDate = datetime.now().date()
            embed=discord.Embed(title=f"Daily Question Leaderboard for {todaysDate}", description="", color=0x00ff00)
            printstr=f"**Daily Question Leaderboard for {todaysDate}**\n\n"
            if leaderboardResults:
                # Process leaderboard results
                for userID, questionsAnswered in leaderboardResults:
                    embed.description += f"<@{userID}>: {questionsAnswered} correct answers today.\n"
                    #printstr += f"<@{userID}>: {questionsAnswered} correct answers today.\n"
            #get the channel from the ShameChannel channelID
            channel = client.get_channel(guildID[2])
            await channel.send(content=printstr, embed=embed, allowed_mentions=discord.AllowedMentions.none())

@tasks.loop(time=time(hour=0, minute=1, second=5, tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")))
async def grant_ranked_token():
    games_conn=sqlite3.connect("games.db",timeout=10)
    games_curs=games_conn.cursor()
    games_curs.execute('''UPDATE GamblingUserStats SET RankedDiceTokens = case when RankedDiceTokens < 3 then RankedDiceTokens + 1 else RankedDiceTokens end''')
    games_conn.commit()
    #check if its christmas day of any year
    if datetime.now().month == 12 and datetime.now().day == 25:
        games_curs.execute('''UPDATE GamblingUserStats SET RankedDiceTokens = RankedDiceTokens + 5''')
        games_conn.commit()
    #games_curs.execute('''SELECT Season FROM RankedDiceGlobals''')
    #current_season = games_curs.fetchone()
    #games_curs.execute('''SELECT ''')
    #games_curs.execute('''UPDATE PlayerSkill SET Rank = Rank - 0.1 WHERE LastPlayed < ? and ProvisionalGames = 0''', (datetime.now() - timedelta(days=2),))
    games_curs.execute(
    '''
    UPDATE PlayerSkill
    SET Rank = Rank - 0.1
    WHERE LastPlayed < ?
      AND ProvisionalGames = 0
      AND EXISTS (
            SELECT 1
            FROM LiveRankedDicePlayers p
            JOIN LiveRankedDiceMatches m
              ON m.ID = p.MatchID
            WHERE p.UserID = PlayerSkill.UserID
              AND m.GuildID = PlayerSkill.GuildID
              AND m.Season = (
                    SELECT Season
                    FROM RankedDiceGlobals
              )
      )
    ''',
    (datetime.now() - timedelta(days=2),)
)
    games_conn.commit()
    games_curs.close()
    games_conn.close()

@tasks.loop(time=time(hour=0, minute=2, second=0, tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")))
async def package_daily_gambling():
    print("Packaging daily gambling totals for auction house...")
    games_conn=sqlite3.connect("games.db",timeout=10)
    games_conn.row_factory = sqlite3.Row
    games_curs=games_conn.cursor()
    today = datetime.now().date()
    #conclude yesterdays game
    rollOverFlag={}
    rollOverAmount=0
    games_curs.execute('''select * from AuctionHousePrize where Date=?''', (today - timedelta(days=1),))
    yesterday_auction_data = games_curs.fetchall()
    #check if there were any rows
    if yesterday_auction_data:
        for row in yesterday_auction_data:
            games_curs.execute('''select CurrentBalance from GamblingUserStats where GuildID=? and UserID=?''', (row['CurrentBidderGuildID'], row['CurrentBidderUserID']))
            bidder_balance = games_curs.fetchone()
            if bidder_balance and bidder_balance[0] >= row['CurrentPrice'] and row['CurrentPrice']>0:
                # Deduct the bid amount from the bidder's balance
                #new_balance = bidder_balance[0] - row['CurrentPrice']
                #new_balance = new_balance + int(row['AmountAuctioned'])
        
                #games_curs.execute('''UPDATE GamblingUserStats SET CurrentBalance=? WHERE GuildID=? AND UserID=?''', (new_balance, row['CurrentBidderGuildID'], row['CurrentBidderUserID']))
                if int(row['AmountAuctioned'])-int(row['CurrentPrice'])>0:
                    games_curs.execute('''Update GamblingUserStats SET AuctionHouseWinnings = AuctionHouseWinnings + ? WHERE GuildID=? AND UserID=?''', (int(row['AmountAuctioned'])-int(row['CurrentPrice']), row['CurrentBidderGuildID'], row['CurrentBidderUserID']))
                else:
                    games_curs.execute('''Update GamblingUserStats SET AuctionHouseLosses = AuctionHouseLosses + ? WHERE GuildID=? AND UserID=?''', (int(row['CurrentPrice'])-int(row['AmountAuctioned']), row['CurrentBidderGuildID'], row['CurrentBidderUserID']))
                games_conn.commit()
                await award_points(-row['CurrentPrice'], row['CurrentBidderGuildID'], row['CurrentBidderUserID'])
                await award_points(int(row['AmountAuctioned']), row['CurrentBidderGuildID'], row['CurrentBidderUserID'])
                await achievementTrigger(row['CurrentBidderGuildID'], row['CurrentBidderUserID'], 'AuctionHouseWinnings')
                await achievementTrigger(row['CurrentBidderGuildID'], row['CurrentBidderUserID'], 'AuctionHouseLosses')
                games_curs.execute('''UPDATE AuctionHousePrize SET HasBeenCleared=1, FinalBidderGuildId = ?, FinalBidderUserId = ? WHERE Date=? AND Zone=?''', (row['CurrentBidderGuildID'], row['CurrentBidderUserID'], today - timedelta(days=1), row['Zone']))
                games_conn.commit()
                #send the winner a dm about their win with the amount spent and the amount earned
                user = client.get_guild(row['CurrentBidderGuildID']).get_member(row['CurrentBidderUserID'])
                if user:
                    try:
                        await user.send(f"Congratulations! You won the auction for {row['Zone']} with a bid of {row['CurrentPrice']} points. You have been awarded {int(row['AmountAuctioned'])} points, resulting in a net gain of {int(row['AmountAuctioned']) - row['CurrentPrice']} points.")
                    except Exception as e:
                        print(f"Failed to send DM to user {row['FinalBidderUserID']}: {e}")
            else:
                rollOverFlag[row['Zone']]=1
                #rollOverAmount+=row['AmountAuctioned']
                games_curs.execute('''INSERT INTO DailyGamblingTotals (Date, GuildID, Category, Funds) VALUES (?, ?, ?, ?)''', (today - timedelta(days=1), 9999999999, row['Zone'], row['TotalAmount']))
                games_conn.commit()
    #set up todays game
    games_curs.execute('''SELECT Category, sum(Funds) from DailyGamblingTotals where Date=date('now', '-1 day', 'localtime') group by Category''')
    yesterday_totals = games_curs.fetchall()
    
    for row in yesterday_totals:
        random_multiplier = random.random()
        random_multiplier=(random_multiplier*.07)+.03
        random_multiplier = round(random_multiplier, 2)
        category = row[0]
        yesterday_total = row[1]
        amount_auctioned = yesterday_total * random_multiplier
        amount_auctioned = round(amount_auctioned)
        games_curs.execute('''INSERT INTO AuctionHousePrize (Date, Zone, TotalAmount, PercentAuctioned, AmountAuctioned, HasRollOver) VALUES (?, ?, ?, ?, ?, ?)''', (today, category, yesterday_total, random_multiplier, amount_auctioned+rollOverAmount, rollOverFlag[f'{category}'] if category in rollOverFlag else 0))
        games_conn.commit()
    games_conn.commit()
    games_curs.close()
    games_conn.close()
    return

@tasks.loop(time=time(hour=0, minute=2, second=15, tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")))
async def daily_achievement_leaderboard_post():
    print("Posting daily achievement leaderboard...")
    games_conn=sqlite3.connect("games.db",timeout=10)
    games_curs=games_conn.cursor()
    games_curs.execute('''SELECT GuildID, FlagShameChannel, ShameChannel from ServerSettings''')
    guilds=games_curs.fetchall()
    for guild in guilds:
        guildID, flagShameChannel, shameChannel = guild
        if flagShameChannel==1 and shameChannel:
            embed = await achievement_leaderboard_generator(guildID=guildID)
            channel = client.get_channel(shameChannel)
            if channel:
                await channel.send(embed=embed)

@tasks.loop(minutes=5, seconds=0)
async def cleanup_abandoned_trivia_loop():
    games_conn = sqlite3.connect("games.db")
    games_curs = games_conn.cursor()
    # Perform cleanup operations on abandoned trivia sessions
    games_curs.execute('''SELECT * FROM ActiveTrivia WHERE Timestamp < ?''', (datetime.now() - timedelta(minutes=5),))
    abandoned_sessions = games_curs.fetchall()
    games_conn.commit()
    games_curs.close()
    games_conn.close()
    for session in abandoned_sessions:
        guildID, userID, messageID, questionID, questionType, questionDifficulty, questionText = session[0], session[1], session[2], session[3], session[4], session[5], session[6]
        await abandoned_trivia_cleanup(guildID, userID, messageID, questionID, questionType, questionDifficulty, questionText)
    return

async def abandoned_trivia_cleanup(guildID: int, userID: int, messageID: int, questionID: int, questionType: str, questionDifficulty: str, questionText: str):
    games_conn=sqlite3.connect('games.db',timeout=10)
    games_curs = games_conn.cursor()
    games_curs.execute('''INSERT INTO Scores (GuildID, UserID, Category, Difficulty, Num_Correct, Num_Incorrect) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(GuildID, UserID, Category, Difficulty) DO UPDATE SET Num_Incorrect = Num_Incorrect + 1;''', (guildID, userID, questionType, questionDifficulty, 0, 1))
    games_curs.execute('''UPDATE QuestionList SET GlobalIncorrect = GlobalIncorrect + 1 WHERE ID=?''', (questionID,))
    games_conn.commit()
    games_curs.execute('''SELECT FlagShameChannel, ShameChannel FROM ServerSettings WHERE GuildID=?''', (guildID,))
    shameSettings = games_curs.fetchone()
    games_curs.execute('''SELECT ID, Question, Answers, Type, Difficulty, ShadowAnswers FROM QuestionList WHERE ID=?''', (questionID,))
    questionData = games_curs.fetchone()
    stealButton=QuestionStealButton(question=questionData,label ="STEAL", style=discord.ButtonStyle.danger)
    games_curs.execute('''INSERT INTO TriviaEventLog (GuildID, UserID, DailyOrRandom, QuestionType, QuestionDifficulty, QuestionText, QuestionAnswers, UserAnswer, ClassicDecision, LLMDecision, LLMText, CurrentQuestionsAnsweredToday, CurrentQuestionsAnsweredTodayCorrect) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''', (guildID, userID, 'abandoned', questionType, questionDifficulty, questionData[1], questionData[2], None, 0, 0, None, 0, 0))
    games_conn.commit()
    view=discord.ui.View(timeout=None)
    view.add_item(stealButton)
    if shameSettings and shameSettings[0] == 1:
        #get the shame channel from the guildID instead
        guild=client.get_guild(guildID)
        shameChannel = guild.get_channel(shameSettings[1])
        
        if shameChannel:
            shameMessage = await shameChannel.send(f"Oops! <@{userID}> didn't give an answer to: {questionText}",allowed_mentions=discord.AllowedMentions.none(),view=view)
            shameMessageID = shameMessage.id
            games_curs.execute('''INSERT INTO ActiveSteals (GuildID, ChannelID, MessageID) VALUES (?, ?, ?)''', (guildID, shameChannel.id, shameMessageID))
            games_conn.commit()
        else:
            #try to get the thread
            shameThread = guild.get_thread(shameSettings[1])
            if shameThread:
                shameMessage = await shameThread.send(f"Oops! <@{userID}> didn't give an answer to: {questionText}",allowed_mentions=discord.AllowedMentions.none(),view=view)
                logging.info(f"view fin: {view.is_finished()} and view dispatched: {view.is_dispatchable()}")
                shameMessageID = shameMessage.id
                games_curs.execute('''INSERT INTO ActiveSteals (GuildID, ChannelID, MessageID) VALUES (?, ?, ?)''', (guildID, shameThread.id, shameMessageID))
                games_conn.commit()
    games_curs.execute('''DELETE FROM ActiveTrivia WHERE GuildID=? AND UserID=? AND MessageID=?''', (guildID, userID, messageID))
    games_conn.commit()
    games_curs.close()
    games_conn.close()




@tasks.loop(hours=1)
async def clear_steals_loop(hard_reset: bool = False):
    print("Clearing old steal messages...")
    games_conn = sqlite3.connect("games.db")
    games_curs = games_conn.cursor()
    # Perform cleanup operations on abandoned trivia sessions
    games_curs.execute('''SELECT GuildID, ChannelID, MessageID, Timestamp FROM ActiveSteals''')
    active_steals = games_curs.fetchall()
    for steal in active_steals:
        await asyncio.sleep(1)  # to avoid rate limits
        guildID, channelID, messageID, timestamp = steal
        print(f"{datetime.now() - datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S')}")
        if datetime.now() - datetime.strptime(timestamp, '%Y-%m-%d %H:%M:%S') > timedelta(hours=1) or hard_reset:
            guild = client.get_guild(guildID)
            if guild:
                print(f"a")
                channel = guild.get_channel(channelID)
                if channel:
                    print(f"d")
                    try:
                        message = await channel.fetch_message(messageID)
                        #grey out the button on the message
                        view=discord.ui.View()
                        button=discord.ui.Button(label="STEAL", style=discord.ButtonStyle.gray, disabled=True)
                        view.add_item(button)
                        await message.edit(view=view)
                    except Exception as e:
                        print(f"Failed to delete steal message {messageID} in guild {guildID}, channel {channelID}: {e}")
                else:
                    thread = await guild.fetch_channel(channelID)
                    if thread:
                        try:
                            message = await thread.fetch_message(messageID)
                            view=discord.ui.View()
                            button=discord.ui.Button(label="STEAL", style=discord.ButtonStyle.gray, disabled=True)
                            view.add_item(button)
                            await message.edit(view=view)
                            #print(f"Failed to delete steal message {messageID} in guild {guildID}, channel {channelID}: {e}")
                        except Exception as e:
                            print(f"Failed to delete steal message {messageID} in guild {guildID}, thread {channelID}: {e}")
            games_curs.execute('''DELETE FROM ActiveSteals WHERE GuildID=? AND ChannelID=? AND MessageID=?''', (guildID, channelID, messageID))
    
    games_conn.commit()
    games_curs.close()
    games_conn.close()
    return
    
@tasks.loop(time=time(hour=0, minute=5, second=10, tzinfo=zoneinfo.ZoneInfo("America/Los_Angeles")))
async def monthly_ranked_dice_reset():
    print("Resetting monthly ranked dice stats...")
    today = datetime.now()
    if today.day != 1:
        return
        #pass
    games_conn=sqlite3.connect("games.db",timeout=10)
    games_curs=games_conn.cursor()
    games_curs.execute('''UPDATE RankedDiceGlobals SET Season = Season + 1''')
    games_conn.commit()
    games_curs.execute('''SELECT UserID, GuildID, Rank, Mu, Sigma, ProvisionalGames FROM PlayerSkill''')
    player_data = games_curs.fetchall()
    for userID, guildID, rank, mu, sigma, provisionalGames in player_data:
        newMu=((mu-25)/5)+25
        newSigma=sigma
        if sigma<5:
            newSigma=sigma*2
        if rank > 20:
            pointsPayout=int(40*(rank-20))
            rankedTokenPayout=int((rank-20)//3)
        else:
            pointsPayout=20
            rankedTokenPayout=1
        games_curs.execute('''UPDATE GamblingUserStats SET RankedDiceTokens = RankedDiceTokens + ? WHERE GuildID=? AND UserID=?''', (rankedTokenPayout, guildID, userID))
        games_conn.commit()
        await award_points(pointsPayout, guildID, userID)
        #try to dm the user about their rewards
        user = await client.fetch_user(userID)
        rankName = await rank_number_to_rank_name(rank)
        games_curs.execute('''UPDATE PlayerSkill SET SeasonalWinCount = 0, SeasonalLossCount = 0, SeasonalGamesPlayed = 0, RANK = case when Rank >21 then 21 else Rank end, Mu = ?, Sigma = ? WHERE GuildID = ? AND UserID = ?''', (newMu, newSigma, guildID, userID))
        games_conn.commit()
        if provisionalGames > 0:
            continue  # Skip provisional players for end-of-season rewards
        #check if a user played the previous season
        games_curs.execute('''SELECT COUNT(*) FROM LiveRankedDicePlayers p JOIN LiveRankedDiceMatches m ON p.MatchID = m.ID WHERE p.UserID = ? AND m.GuildID = ? AND m.Season = (SELECT Season - 1 FROM RankedDiceGlobals)''', (userID, guildID))
        played_last_season = games_curs.fetchone()[0]
        if played_last_season == 0:
            continue  # Skip users who didn't play last season
        try:
            guildName = client.get_guild(int(guildID)).name
            embed=discord.Embed(title=f"Ranked Dice Season Ended in {guildName}!", description=f"The current Ranked Dice season has ended! You achieved a final rank of: {rankName}. As a reward, you have received {pointsPayout} points and {rankedTokenPayout} Ranked Dice tokens!\n\nAt the end of each season if you are in diamond rank or higher, your rank will be reset to diamond 1, your MMR will be slightly reduced based on your end of season rank, and your MMR variance score will be increased to help you get moving faster back up.", color=0x52b138)
            await user.send(embed=embed)
        except Exception as e:
            print(f"Failed to send DM to user {userID} in guild {guildID}: {e}")
            logging.warning(f"Failed to send DM to user {userID} in guild {guildID}: {e}")
        
    games_conn.commit()
    games_curs.close()
    games_conn.close()


##ALL TEMP CODE###################
import os, re, sqlite3, unicodedata

OWNER_ID = 100344687029665792            # your Discord user ID
IMG_ROOT = "p2p_images/connectors"
IMG_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")

def slugify(text):                        # paste your EXACT slugify from p2p_make_image_folders.py
    text = text.replace("'", "").replace("\u2019", "")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or "unnamed"

def find_types(slug):
    db = sqlite3.connect("games.db")
    rows = db.execute("SELECT DISTINCT Type, Name FROM P2P_Connectors "
                      "WHERE lower(Type) IN ('route','trainer')").fetchall()
    db.close()
    return sorted({t.lower() for t, n in rows if slugify(n) == slug})

def missing_count(ctype):
    base = os.path.join(IMG_ROOT, ctype)
    return sum(1 for d in os.listdir(base)
               if not any(f.lower().endswith(IMG_EXTS) for f in os.listdir(os.path.join(base, d))))

async def handle_image_dm(message):
    att = message.attachments[0]
    if not (att.content_type or "").startswith("image/"):
        return
    text = message.content.strip()
    forced = None
    m = re.match(r"^([rt]):\s*(.+)$", text, re.I)      # optional "r:" or "t:" prefix
    if m:
        forced = {"r": "route", "t": "trainer"}[m.group(1).lower()]
        text = m.group(2)
    slug = slugify(text)
    types = [forced] if forced else find_types(slug)
    if not types:
        return await message.reply(f"No route/trainer named '{text}'.")
    if len(types) > 1:
        return await message.reply("Both a route and a trainer match. Prefix with `r:` or `t:`.")
    folder = os.path.join(IMG_ROOT, types[0], slug)
    if not os.path.isdir(folder):
        return await message.reply(f"No folder at {folder}. Run the folder script first.")
    for f in os.listdir(folder):                        # keep exactly one image per folder
        if f.lower().endswith(IMG_EXTS):
            os.remove(os.path.join(folder, f))
    ext = os.path.splitext(att.filename)[1].lower()
    await att.save(os.path.join(folder, slug + (ext if ext in IMG_EXTS else ".png")))
    await message.reply(f"Saved {types[0]}/{slug}. {missing_count(types[0])} {types[0]} folders left.")

class MyClient(commands.Bot):
    ignoreList=[]
    async def on_ready(self):
        #8 f=open(
        print('Logged on as {0}!'.format(self.user))
        #print(random.random())
        channel=client.get_channel(150421071676309504)
        await channel.send("rebooted")
        channel=client.get_channel(1337282148054470808)
        await channel.send("rebooted")
        DB_NAME = "My_DB"
        conn = sqlite3.connect(DB_NAME)
        curs = conn.cursor()

        with open('mainDB_Schemas.sql') as f:
            curs.executescript(f.read())
        
        #mostly for creating the tables in prod
        game_conn = sqlite3.connect("games.db")
        game_curs = game_conn.cursor()
        with open('gamesDB_Schemas.sql') as f:
            game_curs.executescript(f.read())
        game_conn.commit()
        

        currentGuilds=[guild.id for guild in client.guilds]
        print(currentGuilds)
        for guild in currentGuilds:
            curs.execute('''INSERT OR IGNORE INTO ServerSettings (GuildID) VALUES (?);''',(guild,))
            game_curs.execute('''INSERT OR IGNORE INTO GoofsGaffs (GuildID) VALUES (?);''',(guild,))
            game_curs.execute('''INSERT OR IGNORE INTO GamblingUnlockConditions (GuildID) VALUES (?);''',(guild,))
            game_curs.execute('''INSERT OR IGNORE INTO FeatureTimers (GuildID) VALUES (?);''',(guild,))
            game_curs.execute('''INSERT OR IGNORE INTO ServerSettings (GuildID) VALUES (?);''',(guild,))
            game_conn.commit()

        conn.commit()  
        curs.execute('''CREATE INDEX IF NOT EXISTS idx_guild_time ON Master (GuildID, UTCTime)''')
        
        curs.execute("PRAGMA temp_store = MEMORY;")  # Use RAM for temp storage
        curs.execute("PRAGMA synchronous = NORMAL;")  # Speeds up writes
        curs.execute("PRAGMA journal_mode = WAL;")  # Allows concurrent reads/writes
        curs.execute("PRAGMA cache_size = 1000000;")  # Increases cache size
        conn.commit()
        game_conn.commit()
        curs.close()
        conn.close()
        game_curs.close()
        game_conn.close()
        #assignRoles.start()
        #await assignRoles()
        #sched=AsyncIOScheduler()
        #sched.add_job(assignRoles,'interval',seconds=900)
        await clear_steals_loop(hard_reset=True)

        if not cleanup_abandoned_trivia_loop.is_running():
            cleanup_abandoned_trivia_loop.start()
        if not package_daily_gambling.is_running():
            package_daily_gambling.start()
        if not daily_question_leaderboard.is_running():
            daily_question_leaderboard.start()
        if not clear_steals_loop.is_running():
            clear_steals_loop.start()
        if not daily_achievement_leaderboard_post.is_running():
            daily_achievement_leaderboard_post.start()
        if not grant_ranked_token.is_running():
            grant_ranked_token.start()
        if not monthly_ranked_dice_reset.is_running():
            monthly_ranked_dice_reset.start()
        if not daily_poke2poke_leaderboard.is_running():
            daily_poke2poke_leaderboard.start()
        if not create_daily_p2p_matches.is_running():
            create_daily_p2p_matches.start()
        await client.tree.sync()
        
    def __init__(self, *, intents, **options):
        super().__init__(command_prefix='!', intents=intents, **options)
        #self.tree = app_commands.CommandTree(self)

    async def setup_hook(self):
        await self.load_extension('cogs.Other')
        await self.load_extension('cogs.Trivia')
        await self.load_extension('cogs.Games')
        await self.load_extension('cogs.Core')
        await self.load_extension('cogs.Analytics')

        

        #await self.tree.sync()
        print('synced')

    async def on_thread_create(self,thread):
        await thread.join()

    #doesnt run at all if bot is offline at guild invite. be careful
    async def on_guild_join(self, guild):
        DB_NAME = "My_DB"
        conn = sqlite3.connect(DB_NAME)
        curs = conn.cursor()
        curs.execute('''INSERT OR IGNORE INTO ServerSettings (GuildID) VALUES (?);''',(guild.id,))
        
        conn.commit()  
        curs.close()
        conn.close()
        games_conn = sqlite3.connect("games.db")
        games_curs = games_conn.cursor()    
        games_curs.execute('''INSERT INTO GamblingUnlockConditions (GuildID) values (?)''', (guild.id,))
        games_conn.commit()
        games_curs.execute('''INSERT INTO ServerSettings (GuildID) VALUES (?)''', (guild.id,))
        games_conn.commit()
        games_curs.execute('''INSERT OR IGNORE INTO FeatureTimers (GuildID) VALUES (?);''',(guild.id,))
        games_conn.commit()
        games_curs.execute('''INSERT OR IGNORE INTO GoofsGaffs (GuildID) VALUES (?);''',(guild.id,))
        games_conn.commit()
        games_curs.close()
        games_conn.close()

    async def on_reaction_add(self, reaction, user):
        if user.bot:
            return
        gameDB= "games.db"
        game_conn = sqlite3.connect(gameDB)
        game_curs = game_conn.cursor()
        #get the messageID from the featuretimers table pip column
        game_curs.execute('''SELECT LastBonusPipMessage FROM FeatureTimers WHERE GuildID=?''', (reaction.message.guild.id,))
        lastBonusPipMessage = game_curs.fetchone()
        if reaction.emoji=='✅' and lastBonusPipMessage is not None and lastBonusPipMessage[0] == reaction.message.id:
            game_curs.execute('''INSERT INTO Scores ( GuildID, UserID, Category, Difficulty, Num_Correct, Num_Incorrect) VALUES (?, ?, ?, ?, ?, ?) ON CONFLICT(GuildID, UserID, Category, Difficulty) DO UPDATE SET Num_Correct = Num_Correct + 1;''', (reaction.message.guild.id,user.id, 'bonus', 1, 1, 0))
            game_conn.commit()
            try:
                await reaction.message.clear_reaction(reaction.emoji)
                game_curs.execute('''UPDATE FeatureTimers SET LastBonusPipMessage=?, LastBonusPipChannel = ? WHERE GuildID=?''', (None, None, reaction.message.guild.id))
                game_conn.commit()
                await award_points(1, reaction.message.guild.id, user.id)  # Award 5 points for bonus pip
                await achievementTrigger(reaction.message.guild.id, user.id, "bonus")
            except Exception as e:
                print(f"Failed to clear reaction or update DB: {e}")
                msg = await reaction.message.channel.send("I do not have permissions to remove reactions in this channel. Please grant me the 'Manage Messages' permission to use this feature, or add this channel to the ignored channels list using /game-settings-set command to disable all interactions in this channel.", allowed_mentions=discord.AllowedMentions.none())
                await delete_later(msg, 10)
                logging.warning(f"Failed to clear reaction or update DB: {e} in guild {reaction.message.guild.id}, channel {reaction.message.channel.id}")
        game_curs.close()
        game_conn.close()

    async def on_message(self, message):
        if message.author==client.user:
            return
        if message.author.bot:
            #print('bot!')
            if message.author.id==510016054391734273:
                splitstr=message.content.split()
                if "RUINED" in splitstr:
                    await asyncio.sleep(5)
                    await message.channel.send("https://tenor.com/view/death-stranding-2-sisyphus-on-the-beach-hideo-kojima-mountain-climb-gif-9060768058445058879")
            return
        ####TEMP CODE FOR HANDLING IMAGE DMS FROM OWNER####
        if message.guild is None and message.author.id == OWNER_ID and message.attachments:
            return await handle_image_dm(message)
        #await message.channel.send('<a:bubble_irl:1039925482998743160>')
        #for emoji in message.guild.emojis:
            #print(emoji.name)
            #print(emoji.id)
        DB_NAME = "My_DB"
        conn = sqlite3.connect(DB_NAME)
        curs = conn.cursor()

        if not await checkIgnoredChannels(message.channel.id, message.guild.id):
            await smrtGame(message)
            await asyncio.sleep(.05)
            await questionSpawner(message)
        #print('Message from {0.author}: {0.content}'.format(message))
        print(message.guild.name)
        splitstr=message.content.split()
        if len(message.content)>0:
            games_path = "games.db"
            games_conn = sqlite3.connect(games_path, timeout=10)
            games_conn.row_factory = sqlite3.Row  # allows dict-like access
            games_curs = games_conn.cursor()

            games_curs.execute("SELECT FlagGoofsGaffs FROM ServerSettings WHERE GuildID = ?", (message.guild.id,))  
            row = games_curs.fetchone()
            if not await checkIgnoredChannels(message.channel.id, message.guild.id) and row[0]==1:
                games_curs.execute("SELECT * FROM GoofsGaffs WHERE GuildID = ?", (message.guild.id,))
                row = games_curs.fetchone()
                games_curs.execute('''SELECT PingTimestamp, HorseTimestamp, CatTimestamp, MarathonTimestamp, TwitterAltTimestamp FROM UserStats WHERE GuildID = ? AND UserID = ?''', (message.guild.id, message.author.id))
                userStatsTimestamps = games_curs.fetchone()
                if not userStatsTimestamps:
                    games_curs.execute('''INSERT INTO UserStats (GuildID, UserID) VALUES (?, ?)''', (message.guild.id, message.author.id))
                    games_conn.commit()
                    games_curs.execute('''SELECT PingTimestamp, HorseTimestamp, CatTimestamp, MarathonTimestamp, TwitterAltTimestamp FROM UserStats WHERE GuildID = ? AND UserID = ?''', (message.guild.id, message.author.id))
                    userStatsTimestamps = games_curs.fetchone()
                currentDate = datetime.now().date()

                if not row:
                    return None  # no record for this guild

                # assign variables dynamically
                FlagHorse = row["FlagHorse"]
                HorseChance = row["HorseChance"]
                FlagPing = row["FlagPing"]
                FlagMarathon = row["FlagMarathon"]
                MarathonChance = row["MarathonChance"]
                FlagCat = row["FlagCat"]
                CatChance = row["CatChance"]
                FlagTwitterAlt = row["FlagTwitterAlt"]
                TwitterAltChance = row["TwitterAltChance"]


                if "girlcockx.com" in message.content and FlagTwitterAlt:
                    UserStatTwitterTimestamp = userStatsTimestamps["TwitterAltTimestamp"]
                    #convert it into an actual timestamp date only
                    UserStatTwitterTimestamp = datetime.strptime(UserStatTwitterTimestamp, '%Y-%m-%d').date()
                    statsFlag=0
                    if currentDate != UserStatTwitterTimestamp:
                        statsFlag=1
                    r=random.random.random()
                    #10% chance of response
                    if r<TwitterAltChance:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET TwitterAltTimestamp = ?, TwitterAltHitCount = TwitterAltHitCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                        resposneImage=discord.File("images/based_on_recent_events.png", filename="response.png")
                        await message.reply(file=resposneImage)
                    else:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET TwitterAltTimestamp = ?, TwitterAltMissCount = TwitterAltMissCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    games_conn.commit()
                    #print("hold")

                if "horse" in message.content.lower() and FlagHorse:
                    #do the same thing as TwitterAlt
                    UserStatHorseTimestamp = userStatsTimestamps["HorseTimestamp"]
                    #convert it into an actual timestamp date only
                    UserStatHorseTimestamp = datetime.strptime(UserStatHorseTimestamp, '%Y-%m-%d').date()
                    statsFlag=0
                    if currentDate != UserStatHorseTimestamp:
                        statsFlag=1
                    r=random.random()
                    #25% chance of response
                    if r<HorseChance:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET HorseTimestamp = ?, HorseHitCount = HorseHitCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                        resposneImage=discord.File("images/horse.gif", filename="respoonse.gif")
                        await message.reply(file=resposneImage)
                        #print("hold")
                    else:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET HorseTimestamp = ?, HorseMissCount = HorseMissCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    games_conn.commit()
                    await achievementTrigger(message.guild.id, message.author.id, "HorseHitCount")

                if splitstr[0].lower()=='cat' and FlagCat:
                    UserStatCatTimestamp = userStatsTimestamps["CatTimestamp"]
                    #convert it into an actual timestamp date only
                    UserStatCatTimestamp = datetime.strptime(UserStatCatTimestamp, '%Y-%m-%d').date()
                    statsFlag=0
                    if currentDate != UserStatCatTimestamp:
                        statsFlag=1
                    await asyncio.sleep(1)  # wait a bit for reactions to register
                    r= random.random()
                    if r<CatChance:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET CatTimestamp = ?, CatHitCount = CatHitCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                            games_conn.commit()
                        await asyncio.sleep(.5)  # give it a second to make it more dramatic
                        resposneImage=discord.File("images/cats/cat_laugh.gif", filename="cat_laugh.gif")
                        await message.reply(file=resposneImage)
                    else:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET CatTimestamp = ?, CatMissCount = CatMissCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                            games_conn.commit()

                    # newMessage= await message.channel.fetch_message(message.id)
                    # reactions = newMessage.reactions
                    # for reaction in reactions:
                    #     userList=[user async for user in reaction.users()]
                    #     for user in userList:
                    #         if user.id == 966695034340663367:
                    #             r= random.random()
                    #             if r<CatChance:
                    #                 if statsFlag==1:
                    #                     games_curs.execute('''UPDATE UserStats SET CatTimestamp = ?, CatHitCount = CatHitCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    #                 await asyncio.sleep(.5)  # give it a second to make it more dramatic
                    #                 resposneImage=discord.File("images/cat_laugh.gif", filename="cat_laugh.gif")
                    #                 await message.reply(file=resposneImage)
                    #             else:
                    #                 if statsFlag==1:
                    #                     games_curs.execute('''UPDATE UserStats SET CatTimestamp = ?, CatMissCount = CatMissCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    #games_conn.commit()
                    await achievementTrigger(message.guild.id, message.author.id, "CatHitCount")

                if "marathon" in message.content.lower() and FlagMarathon:
                    UserStatMarathonTimestamp = userStatsTimestamps["MarathonTimestamp"]
                    #convert it into an actual timestamp date only
                    UserStatMarathonTimestamp = datetime.strptime(UserStatMarathonTimestamp, '%Y-%m-%d').date()
                    statsFlag=0
                    if currentDate != UserStatMarathonTimestamp:
                        statsFlag=1
                    r=random.random()
                    if r<MarathonChance:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET MarathonTimestamp = ?, MarathonHitCount = MarathonHitCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                        resposneImage=discord.File("images/marathon.gif", filename="respoonse.gif")
                        await message.reply(file=resposneImage)
                        #print("hold")
                    else:
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET MarathonTimestamp = ?, MarathonMissCount = MarathonMissCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    games_conn.commit()
                    await achievementTrigger(message.guild.id, message.author.id, "MarathonHitCount")

                if (splitstr[0].lower()=='ping' and FlagPing):
                    # if message.author.id==100344687029665792:
                    #     await message.channel.send("pong")
                        
                        
                    #else:
                    UserStatPingTimestamp = userStatsTimestamps["PingTimestamp"]
                    #convert it into an actual timestamp date only
                    UserStatPingTimestamp = datetime.strptime(UserStatPingTimestamp, '%Y-%m-%d').date()
                    statsFlag=0
                    if currentDate != UserStatPingTimestamp:
                        statsFlag=1
                    rand=random.random()
                    if rand<.2:
                        await message.channel.send("pong")
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET PingTimestamp = ?, PingPongCount = PingPongCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    elif rand<.4:
                        await message.channel.send("song")
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET PingTimestamp = ?, PingSongCount = PingSongCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    elif rand<.6:
                        await message.channel.send("dong")
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET PingTimestamp = ?, PingDongCount = PingDongCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    elif rand<.8:
                        await message.channel.send("long")
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET PingTimestamp = ?, PingLongCount = PingLongCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    elif rand<.99:
                        await message.channel.send("kong")
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET PingTimestamp = ?, PingKongCount = PingKongCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    else:
                        await message.channel.send("you found the special message. here is your gold star!")
                        if statsFlag==1:
                            games_curs.execute('''UPDATE UserStats SET PingTimestamp = ?, PingGoldStarCount = PingGoldStarCount + 1 WHERE GuildID = ? AND UserID = ?''', (currentDate, message.guild.id, message.author.id))
                    games_conn.commit()
                    await achievementTrigger(message.guild.id, message.author.id, "PingPongCount")
                    await achievementTrigger(message.guild.id, message.author.id, "PingSongCount")
                    await achievementTrigger(message.guild.id, message.author.id, "PingDongCount")
                    await achievementTrigger(message.guild.id, message.author.id, "PingLongCount")
                    await achievementTrigger(message.guild.id, message.author.id, "PingKongCount")
                    await achievementTrigger(message.guild.id, message.author.id, "PingGoldStarCount")
            games_curs.close()
            games_conn.close()



        #inserting row into master db table          
        tp='''INSERT INTO Master (GuildName,GuildID, UserName, UserID, ChannelName, ChannelID, UTCTime) VALUES (?,?,?,?,?,?,?);'''
        data=(message.guild.name,str(message.guild.id),message.author.name,str(message.author.id),message.channel.name,str(message.channel.id),str(message.created_at.utcnow()))
        curs.execute(tp,data)


        #inserting emote data into db table
        pattern=r'<(?P<animated>a?):(?P<name>[a-zA-Z0-9_]{2,32}):(?P<id>[0-9]{18,22})>'
        for match in re.finditer(pattern, message.content):
            #print(match.group('name'))
            #print(match.group('id'))
            #print(match.group('animated'))
            isInServer=0
            for emoji in message.guild.emojis:
                if emoji.id==int(match.group('id')):
                    isInServer=1
            if isInServer==1:
                #await message.channel.send('emoji in guild')
                insertStr='''INSERT INTO InServerEmoji (GuildName,GuildID, UserName, UserID, ChannelName, ChannelID, UTCTime, EmojiID, EmojiName, AnimatedFlag) VALUES (?,?,?,?,?,?,?,?,?,?);'''
                Emojidata=(message.guild.name,str(message.guild.id),message.author.name,str(message.author.id),message.channel.name,str(message.channel.id),str(message.created_at.utcnow()),match.group('id'), match.group('name'),match.group('animated'))
                curs.execute(insertStr,Emojidata)
            else:
                print('emoji not in guild')
                insertStr='''INSERT INTO OutOfServerEmoji (GuildName,GuildID, UserName, UserID, ChannelName, ChannelID, UTCTime, EmojiID, EmojiName, AnimatedFlag) VALUES (?,?,?,?,?,?,?,?,?,?);'''
                Emojidata=(message.guild.name,str(message.guild.id),message.author.name,str(message.author.id),message.channel.name,str(message.channel.id),str(message.created_at.utcnow()),match.group('id'), match.group('name'),match.group('animated'))
                curs.execute(insertStr,Emojidata)
                #await message.channel.send('emoji not in guild')


        conn.commit()
        #Close DB
        curs.close()
        conn.close()


intents=discord.Intents.all()
client = MyClient(intents=intents) 
context.bot=client
script_dir = os.path.dirname(os.path.abspath(__file__))
os.chdir(script_dir)

#~~~~~~~~~~~~~~~~~~~~~~~~~~LOGGING SETUP~~~~~~~~~~~~~~~~~~~~~~~~~~#
logger = logging.getLogger()
logger.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(asctime)s:%(levelname)s:%(name)s: %(message)s')
class LevelFilter(logging.Filter):
    def __init__(self, level):
        super().__init__()
        self.level = level

    def filter(self, record):
        return record.levelno == self.level
debug_handler = logging.FileHandler('logs/debug.log')
info_handler = logging.FileHandler('logs/info.log')
warning_handler = logging.FileHandler('logs/warning.log')
error_handler = logging.FileHandler('logs/error.log')
for h in (debug_handler, info_handler, warning_handler, error_handler):
    h.setFormatter(formatter)
    h.setLevel(logging.DEBUG)

debug_handler.addFilter(LevelFilter(logging.DEBUG))
info_handler.addFilter(LevelFilter(logging.INFO))
warning_handler.addFilter(LevelFilter(logging.WARNING))
error_handler.addFilter(LevelFilter(logging.ERROR))

logger.addHandler(debug_handler)
logger.addHandler(info_handler)
logger.addHandler(warning_handler)
logger.addHandler(error_handler)

unified_handler = logging.FileHandler('logs/log_file.log')
unified_handler.setLevel(logging.DEBUG)   # capture everything
unified_handler.setFormatter(logging.Formatter('%(asctime)s - %(levelname)s - %(message)s'))

logger.addHandler(unified_handler)

discord_handler = logging.FileHandler('logs/discord.log')
discord_handler.setLevel(logging.WARNING)
discord_handler.setFormatter(formatter)
logger.addHandler(discord_handler)

logger.propagate = False
#log_file_path = 'log_file.log' 
#logging.basicConfig(filename=log_file_path, level=logging.DEBUG, format='%(asctime)s - %(levelname)s - %(message)s')

# logger.debug("Debug message")
# logger.info("Info message")
# logger.warning("Warning message")
# logger.error("Error message")
FOToken=open('Token/Token',"r")
token=FOToken.readline()
client.run(token)#, log_handler=discord_handler, log_level=logging.DEBUG, log_formatter=formatter
