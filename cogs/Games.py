import discord
from discord import app_commands
from discord.ext import commands
import sqlite3
import asyncio
import random
from datetime import datetime, timedelta
import json
import re
import time
import trueskill
import logging
from collections import deque
import os
import unicodedata
from Helpers.Helpers import create_user_db_entry, numToGrade, delete_later, isAuthorized, achievementTrigger, achievement_leaderboard_generator, auction_house_command, ButtonLockout, rank_number_to_rank_name, leaderboard_generator, generate_yesterdays_doku_data, load_graph, load_tiers, Rules, make_daily_row, bfs, analyze, describe

MAX_STEPS = 6

class GradeReport(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="grade-report", description="shows your grade report for the server")
    @app_commands.choices(visibility=[
        app_commands.Choice(name="public", value="public"),
        app_commands.Choice(name="private", value="private")
    ])
    async def gradereport(self, interaction: discord.Interaction, visibility: app_commands.Choice[str]):
        gamesDB = "games.db"
        games_conn = sqlite3.connect(gamesDB)
        games_curs = games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName, CommandParameters) VALUES (?, ?, ?, ?)''', (interaction.guild.id, interaction.user.id, "grade-report", f"visibility: {visibility.value}"))
        games_conn.commit()
        await create_user_db_entry(interaction.guild.id, interaction.user.id)
        games_curs.execute('''select Category, Difficulty, Num_Correct, Num_Incorrect, RemovedIncorrect from Scores where GuildID = ? and UserID = ? order by category, difficulty''', (interaction.guild.id, interaction.user.id))
        rows = games_curs.fetchall()
        if not rows:
            await interaction.response.send_message("You have no scores recorded for this server.", ephemeral=True)
            games_curs.close()
            games_conn.close()
            return
        outstr = "```Your Grade Report:"
        accumulationStr = ""
        previousCategory = ""
        previousDifficulty = 5
        for row in rows:
            category = row[0]
            difficulty = row[1]
            num_correct = row[2]
            num_incorrect = row[3]
            removed_incorrect = row[4]
            total = num_correct + (num_incorrect - removed_incorrect)
            if total>0:
                if previousCategory != category:
                    fillSlashes=5-previousDifficulty
                    for i in range(fillSlashes):
                        accumulationStr += f"-/"
                    outstr += accumulationStr
                    outstr = outstr[:-1]
                    accumulationStr = f"\n{category:<17}"
                    
                    fillIn=difficulty-1
                    for i in range(fillIn):
                        accumulationStr += f"-/"
                elif difficulty-previousDifficulty > 1:
                    diff=difficulty-previousDifficulty
                    diff=diff-1
                    for i in range(diff):
                        accumulationStr += f"-/"
                    previousDifficulty = difficulty
                previousCategory = category
                previousDifficulty = difficulty
                percentage = (num_correct / total) * 100
                grade = await numToGrade(percentage)
                accumulationStr += f"{grade}/"
                #outstr += accumulationStr
            # if total > 0:
            #     percentage = (num_correct / total) * 100
            #     grade = await numToGrade(percentage)
            #     outstr += f"Grade {difficulty:<1}{category:<20}{grade:<4}\n"
            else:
                outstr += f"Category: {category}, Difficulty: {difficulty}, No attempts recorded.\n"
        outstr += accumulationStr
        outstr += "```"
        await interaction.response.send_message(outstr, ephemeral=(visibility.value == "private"))
        
        games_curs.close()
        games_conn.close()

class Leaderboard(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    @app_commands.command(name="leaderboard", description="various leaderboards")
    @app_commands.choices(subtype=[
        app_commands.Choice(name="bonus-points", value="pip"),
        app_commands.Choice(name="coin-flip", value="flip"),
        app_commands.Choice(name="balance", value="balance"),
        app_commands.Choice(name="achievement-score", value="achievement-score"),
        app_commands.Choice(name="ranked-dice", value="ranked-dice")
    ])
    @app_commands.choices(visibility=[
        app_commands.Choice(name="public", value="public"),
        app_commands.Choice(name="private", value="private")
    ])
    async def leaderboard(self, interaction: discord.Interaction, subtype: app_commands.Choice[str], visibility: app_commands.Choice[str]):
        gamesDB = "games.db"
        games_conn = sqlite3.connect(gamesDB)
        games_curs = games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName, CommandParameters) VALUES (?, ?, ?, ?)''', (interaction.guild.id, interaction.user.id, "leaderboard", f"subtype: {subtype.value}, visibility: {visibility.value}"))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        privMsg=True if visibility.value=="private" else False
        await interaction.response.defer(thinking=True,ephemeral=privMsg)
        embed=discord.Embed(title="Leaderboard", color=0x228a65)
        embed = await leaderboard_generator(guildID = str(interaction.guild.id), type=subtype.value, visibility=privMsg, interaction=interaction, embed=embed)
        refreshButton = leaderboard_refresh_button(subtype=subtype.value, visibility=privMsg, guild_id=str(interaction.guild.id))
        view = discord.ui.View(timeout=None)
        view.add_item(refreshButton)
        msg = await interaction.followup.send(embed=embed, ephemeral=privMsg, view=view)
        if subtype.value == "flip":
            asyncio.create_task(delete_later(message=msg, time=60))
        

class leaderboard_refresh_button(discord.ui.Button):
    def __init__(self, subtype: str, visibility: bool, guild_id: str):
        super().__init__(label="Refresh Leaderboard", style=discord.ButtonStyle.primary)
        self.subtype = subtype
        self.visibility = visibility
        self.guild_id = guild_id

    async def callback(self, interaction: discord.Interaction):
        embed = discord.Embed(title="Leaderboard", color=0x228a65)
        embed = await leaderboard_generator(guildID=self.guild_id, type=self.subtype, visibility=self.visibility, interaction=interaction, embed=embed)
        await interaction.response.edit_message(embed=embed)


class FlipGame(commands.Cog):
    def __init__(self, client):
        self.client = client

    @app_commands.command(name="flip",description="Flip a coin")
    async def flip_coin(self, interaction: discord.Interaction):
        #check if the user has a row with this guild in the coinFlipLeaderboard table
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_curs = games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName) VALUES (?, ?, ?)''', (interaction.guild.id, interaction.user.id, "flip"))
        games_conn.commit()
        #check if the users row exists
        games_curs.execute('''SELECT * FROM coinFlipLeaderboard WHERE UserID=?''', (interaction.user.id,))
        row = games_curs.fetchone()
        streak = 0
        if row is None:
            # If the row doesn't exist, create it
            games_curs.execute('''INSERT INTO coinFlipLeaderboard (UserID) VALUES (?)''', (interaction.user.id,))
        else:
            streak = row[1]  # Get the current streak from the database
        games_conn.commit()
        description=f"Your current coin flip streak is {streak}."
        flipButton = FlipButton(user_id=interaction.user.id, guild_id=interaction.guild.id)
        view = discord.ui.View(timeout=None)
        view.add_item(flipButton)
        await interaction.response.send_message(description, ephemeral=True,view=view)
        #result = "heads" if random.random() < 0.5 else "tails"
        #await interaction.followup.send(f"The coin landed on {result}!")

class FlipButton(discord.ui.Button):
    def __init__(self, user_id=None, guild_id=None):
        super().__init__(label="Flip a Coin", style=discord.ButtonStyle.primary)
        self.user_id = user_id
        self.guild_id = guild_id

    async def callback(self, interaction: discord.Interaction):
        result = 1 if random.random() < 0.5 else 0
        #update the table with +1 if heads, set to 0 if tails
        games_db = "games.db"
        games_conn = sqlite3.connect(games_db)
        games_curs = games_conn.cursor()
        if result == 1:
            #modify to also pass in the current timestamp
            games_curs.execute('''UPDATE coinFlipLeaderboard SET CurrentStreak = CurrentStreak + 1, LastFlip=?, TimesFlipped = TimesFlipped + 1, TotalHeads = TotalHeads + 1, CurrentTailsStreak = 0 WHERE UserID=?''', (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), interaction.user.id))
            games_conn.commit()
            await achievementTrigger(interaction.guild.id, interaction.user.id, 'CurrentStreak')
            await achievementTrigger(interaction.guild.id, interaction.user.id, 'TimesFlipped')
        else:
            games_curs.execute('''UPDATE coinFlipLeaderboard SET CurrentStreak = 0, LastFlip=?, TimesFlipped = TimesFlipped + 1, CurrentTailsStreak = CurrentTailsStreak + 1, TotalTails = TotalTails + 1 WHERE UserID=?''', (datetime.now().strftime('%Y-%m-%d %H:%M:%S'), interaction.user.id))
            games_conn.commit()
        games_conn.commit()
        games_curs.execute('''SELECT * FROM coinFlipLeaderboard WHERE UserID=?''', (interaction.user.id,))
        row = games_curs.fetchone()
        #update the content of the message the button is attached to
        await interaction.response.edit_message(content=f"The coin landed on {'heads' if result == 1 else 'tails'}! your streak is now {row[1]}")
        self.label = "Flip again?"
        return

class GameSettingsGet(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="game-settings-get", description="Get server settings")
    async def serversettingscommandget(self, interaction: discord.Interaction):
        #get and display all values in the serversettings table for the given server
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_curs = games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName) VALUES (?, ?, ?)''', (interaction.guild.id, interaction.user.id, "game-settings-get"))
        games_conn.commit()
        games_curs.execute("SELECT * FROM ServerSettings WHERE GuildID = ?", (interaction.guild.id,))
        rows = games_curs.fetchall()
        if not rows:
            await interaction.response.send_message("No server settings found.")
            return
        columns= [desc[0] for desc in games_curs.description]
        settings = "\n".join([f"{col}: {val}" for col, val in zip(columns, rows[0])])
        settings = re.sub(r'\b(\d{17,19})\b', r'<#\1>', settings)
        await interaction.response.send_message(f"Server settings for {interaction.guild.name}:\n{settings}")

        games_curs.close()
        games_conn.close()

class GoofsSettingsGet(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="goofs-settings-get", description="Get goofs and gaffs settings")
    async def goofs_settings_command_get(self, interaction: discord.Interaction):
        # Get and display the goofs and gaffs setting for the given server
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_curs = games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName) VALUES (?, ?, ?)''', (interaction.guild.id, interaction.user.id, "goofs-settings-get"))
        games_conn.commit()
        games_curs.execute("SELECT * FROM GoofsGaffs WHERE GuildID = ?", (interaction.guild.id,))
        rows = games_curs.fetchall()
        if not rows:
            await interaction.response.send_message("No server settings found.")
            return
        columns= [desc[0] for desc in games_curs.description]
        settings = "\n".join([f"{col}: {val}" for col, val in zip(columns, rows[0])])
        settings = re.sub(r'\b(\d{17,19})\b', r'<#\1>', settings)
        await interaction.response.send_message(f"Goofs and Gaffs settings for {interaction.guild.name}:\n{settings}")

        games_curs.close()
        games_conn.close()

class GameSettingsSet(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="game-settings-set", description="Manage game settings")
    @app_commands.describe(numberofquestionsperday="Number of random questions a user can answer per day")
    @app_commands.describe(questiontimeout="Timeout in seconds for random questions that appear in the chat")
    @app_commands.describe(pipchance="The base chance that a message will trigger a bonus pip reaction. chance goes from 0 -> X over a period of time to mitigate spam. .1=10% 1=100%")
    @app_commands.describe(questionchance="The base chance that a random question will be asked in chat following a users message. .1=10% 1=100%")
    @app_commands.describe(flagshamechannel="Flag to enable or disable the shame channel feature. 1 is on 0 is off")
    @app_commands.describe(shamechannel="Channel ID for the shame channel where incorrect answers are posted")
    @app_commands.describe(flagignoredchannels=" 0 is off, 1 is blacklist, 2 is whitelist")
    @app_commands.describe(ignoredchannels="Channel ID for the ignored channels to add or remove")
    @app_commands.describe(whitelistchannels="Channel ID for the whitelist channels to add or remove")
    @app_commands.describe(flaggoofsgaffs="Flag to enable chat response goofs and gaffs. 1 is on 0 is off")
    @app_commands.describe(flagachievements="Flag to enable or disable achievements. 1 is on 0 is off")
    async def gamesettingscommandset(self, interaction: discord.Interaction, numberofquestionsperday: int = None, questiontimeout: int = None, pipchance: float = None, questionchance: float = None, flagshamechannel: int = None, shamechannel: str = None, flagignoredchannels: int = None, ignoredchannels: str = None, whitelistchannels: str = None, flaggoofsgaffs: int = None, flagachievements: int = None):
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_curs = games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName, CommandParameters) VALUES (?, ?, ?, ?)''', (interaction.guild.id, interaction.user.id, "game-settings-set", f"'numberofquestionsperday': {numberofquestionsperday}, 'questiontimeout': {questiontimeout}, 'pipchance': {pipchance}, 'questionchance': {questionchance}, 'flagshamechannel': {flagshamechannel}, 'shamechannel': {shamechannel}, 'whitelistchannels': {whitelistchannels}, 'flagignoredchannels': {flagignoredchannels}, 'ignoredchannels': {ignoredchannels}, 'flaggoofsgaffs': {flaggoofsgaffs}, 'flagachievements': {flagachievements}'"))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        if not await isAuthorized(str(interaction.user.id), str(interaction.guild.id), self.client):
            await interaction.response.send_message("You are not authorized to use this command. ask an administrator to authorize you using the /addAuthorizedUser command.",ephemeral=True)
            return
        #go through each parameter and if it is not none, update the database with its new value
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_curs = games_conn.cursor()
        changedSettings=""
        errorString=""
        if numberofquestionsperday is not None:
            if numberofquestionsperday < 1:
                errorString+=f"Number of questions per day must be at least 1.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET NumQuestionsPerDay = ? WHERE GuildID = ?", (numberofquestionsperday, interaction.guild.id))
                changedSettings+=f"Number of questions per day updated to {numberofquestionsperday}\n"
        if questiontimeout is not None:
            if questiontimeout < 1:
                errorString+=f"Question timeout must be at least 1 second.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET QuestionTimeout = ? WHERE GuildID = ? ", (questiontimeout, interaction.guild.id))
                changedSettings+=f"Question timeout updated to {questiontimeout}\n"
        if pipchance is not None:
            if pipchance <= 0:
                errorString+=f"Pip chance must be above 0.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET PipChance = ? WHERE GuildID = ?", (pipchance, interaction.guild.id))
                changedSettings+=f"Pip chance updated to {pipchance}\n"
        if questionchance is not None:
            if questionchance <= 0:
                errorString+=f"Question chance must be above 0.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET QuestionChance = ? WHERE GuildID = ?", (questionchance, interaction.guild.id))
                changedSettings+=f"Question chance updated to {questionchance}\n"
        if flagshamechannel is not None:
            if flagshamechannel not in [0, 1]:
                errorString+=f"Flag shame channel must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET FlagShameChannel = ? WHERE GuildID = ?", (flagshamechannel, interaction.guild.id))
                changedSettings+=f"Shame channel flag updated to {flagshamechannel}\n"
        if shamechannel is not None:
            #check to see if the id is a valid channel in this server
            if int(shamechannel) not in [channel.id for channel in interaction.guild.text_channels] and int(shamechannel) not in [thread.id for thread in interaction.guild.threads]:
                errorString+=f"Shame channel must be a valid text channel or thread in this server.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET ShameChannel = ? WHERE GuildID = ?", (shamechannel, interaction.guild.id))
                changedSettings+=f"Shame channel updated to <#{shamechannel}>\n"
        if flagignoredchannels is not None:
            if flagignoredchannels not in [0, 1, 2]:
                errorString+=f"Flag ignored channels must be 0, 1, or 2 to represent off, on, or whitelist mode.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET FlagIgnoredChannels = ? WHERE GuildID = ?", (flagignoredchannels, interaction.guild.id))
                changedSettings+=f"Ignored channels flag updated to {flagignoredchannels}\n"
        if ignoredchannels is not None:
            #check to see if the id is a valid channel in this server
            if int(ignoredchannels) not in [channel.id for channel in interaction.guild.text_channels] and int(ignoredchannels) not in [thread.id for thread in interaction.guild.threads]:
                errorString+=f"Ignored channels must be valid text channels or threads in this server.\n"
            else:
                #pull list from db and turn the string back into a list
                games_curs.execute("SELECT IgnoredChannels FROM ServerSettings WHERE GuildID = ?", (interaction.guild.id,))
                result = games_curs.fetchone()
                if result and result[0]:
                    ignoredchannels_list = json.loads(result[0])
                    if ignoredchannels not in ignoredchannels_list:
                        ignoredchannels_list.append(ignoredchannels)
                        ignoredchannels_json=json.dumps(ignoredchannels_list)
                        #ignoredchannels = json.dumps(ignoredchannels_list)
                        games_curs.execute("UPDATE ServerSettings SET IgnoredChannels = ? WHERE GuildID = ?", (ignoredchannels_json, interaction.guild.id))
                        changedSettings+=f"Ignored channels added <#{ignoredchannels}>\n"
                    else:
                        ignoredchannels_list.remove(ignoredchannels)
                        ignoredchannels_json = json.dumps(ignoredchannels_list)
                        games_curs.execute("UPDATE ServerSettings SET IgnoredChannels = ? WHERE GuildID = ?", (ignoredchannels_json, interaction.guild.id))
                        changedSettings+=f"Ignored channels removed <#{ignoredchannels}>\n"
                else:
                    ignoredchannels_json = json.dumps([ignoredchannels])
                    games_curs.execute("UPDATE ServerSettings SET IgnoredChannels = ? WHERE GuildID = ?", (ignoredchannels_json, interaction.guild.id))
                    changedSettings+=f"Ignored channels set to <#{ignoredchannels}>\n"

        if whitelistchannels is not None:
            #check to see if the id is a valid channel in this server
            if int(whitelistchannels) not in [channel.id for channel in interaction.guild.text_channels] and int(whitelistchannels) not in [thread.id for thread in interaction.guild.threads]:
                errorString+=f"Whitelist channels must be valid text channels in this server.\n"
            else:
                #pull list from db and turn the string back into a list
                games_curs.execute("SELECT WhitelistChannels FROM ServerSettings WHERE GuildID = ?", (interaction.guild.id,))
                result = games_curs.fetchone()
                if result and result[0]:
                    whitelistchannels_list = json.loads(result[0])
                    if whitelistchannels not in whitelistchannels_list:
                        whitelistchannels_list.append(whitelistchannels)
                        whitelistchannels_json=json.dumps(whitelistchannels_list)
                        #whitelistchannels = json.dumps(whitelistchannels_list)
                        games_curs.execute("UPDATE ServerSettings SET WhitelistChannels = ? WHERE GuildID = ?", (whitelistchannels_json, interaction.guild.id))
                        changedSettings+=f"Whitelist channels added <#{whitelistchannels}>\n"
                    else:
                        whitelistchannels_list.remove(whitelistchannels)
                        whitelistchannels_json = json.dumps(whitelistchannels_list)
                        games_curs.execute("UPDATE ServerSettings SET WhitelistChannels = ? WHERE GuildID = ?", (whitelistchannels_json, interaction.guild.id))
                        changedSettings+=f"Whitelist channels removed <#{whitelistchannels}>\n"
                else:
                    whitelistchannels_json = json.dumps([whitelistchannels])
                    games_curs.execute("UPDATE ServerSettings SET WhitelistChannels = ? WHERE GuildID = ?", (whitelistchannels_json, interaction.guild.id))
                    changedSettings+=f"Whitelist channels set to <#{whitelistchannels}>\n"

        if flaggoofsgaffs is not None:
            if flaggoofsgaffs not in [0, 1]:
                errorString+=f"Flag goofs and gaffs must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET FlagGoofsGaffs = ? WHERE GuildID = ?", (flaggoofsgaffs, interaction.guild.id))
                changedSettings+=f"Goofs and gaffs flag updated to {flaggoofsgaffs}\n"
        if flagachievements is not None:
            if flagachievements not in [0, 1]:
                errorString+=f"Flag achievements must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE ServerSettings SET FlagAchievements = ? WHERE GuildID = ?", (flagachievements, interaction.guild.id))
                changedSettings+=f"Achievements flag updated to {flagachievements}\n"
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        outstr=""
        if changedSettings!="":
            outstr+=f"Changes:\n{changedSettings}\n"
        if errorString!="":
            outstr+=f"Errors:\n{errorString}"
        if outstr=="":
            outstr="No changes made."
        await interaction.response.send_message(outstr)

class GoofsSettingsSet(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="goofs-settings-set",description="Set goofs and gaffs settings")
    @app_commands.describe(flaghorse="1 is on 0 is off")
    @app_commands.describe(horsechance="0-1 decimal")
    @app_commands.describe(flagcat="1 is on 0 is off. requires catbot to work")
    @app_commands.describe(catchance="0-1 decimal")
    @app_commands.describe(flagping="1 is on 0 is off.")
    @app_commands.describe(flagmarathon="1 is on 0 is off.")
    @app_commands.describe(marathonchance="0-1 decimal")
    @app_commands.describe(flagtwitteralt="1 is on 0 is off.")
    @app_commands.describe(twitteraltchance="0-1 decimal")
    async def goofs_settings_command_set(self, interaction: discord.Interaction, flaghorse: int = None, horsechance: float = None, flagcat: int = None, catchance: float = None, flagping: int = None, flagmarathon: int = None, marathonchance: float = None, flagtwitteralt: int = None, twitteraltchance: float = None):
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_curs=games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName, CommandParameters) VALUES (?, ?, ?, ?)''', (interaction.guild.id, interaction.user.id, "goofs-settings-set", f"'flaghorse': {flaghorse}, 'horsechance': {horsechance}, 'flagcat': {flagcat}, 'catchance': {catchance}, 'flagping': {flagping}, 'flagmarathon': {flagmarathon}, 'marathonchance': {marathonchance}, 'flagtwitteralt': {flagtwitteralt}, 'twitteraltchance': {twitteraltchance}"))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        if not await isAuthorized(str(interaction.user.id), str(interaction.guild.id), self.client):
            await interaction.response.send_message("You are not authorized to use this command.")
            return

        games_conn=sqlite3.connect("games.db",timeout=10)
        games_curs=games_conn.cursor()
        changedSettings=""
        errorString=""
        if flaghorse is not None:
            if flaghorse not in [0, 1]:
                errorString+=f"Flag horse must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET FlagHorse = ? WHERE GuildID = ?", (flaghorse, interaction.guild.id))
                changedSettings+=f"Horse flag updated to {flaghorse}\n"
        if horsechance is not None:
            if horsechance <= 0:
                errorString+=f"Horse chance must be above 0.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET HorseChance = ? WHERE GuildID = ?", (horsechance, interaction.guild.id))
                changedSettings+=f"Horse chance updated to {horsechance}\n"
        if flagcat is not None:
            if flagcat not in [0, 1]:
                errorString+=f"Flag cat must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET FlagCat = ? WHERE GuildID = ?", (flagcat, interaction.guild.id))
                changedSettings+=f"Cat flag updated to {flagcat}\n"
        if catchance is not None:
            if catchance <= 0:
                errorString+=f"Cat chance must be above 0.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET CatChance = ? WHERE GuildID = ?", (catchance, interaction.guild.id))
                changedSettings+=f"Cat chance updated to {catchance}\n"
        if flagping is not None:
            if flagping not in [0, 1]:
                errorString+=f"Flag ping must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET FlagPing = ? WHERE GuildID = ?", (flagping, interaction.guild.id))
                changedSettings+=f"Ping flag updated to {flagping}\n"
        if flagmarathon is not None:
            if flagmarathon not in [0, 1]:
                errorString+=f"Flag marathon must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET FlagMarathon = ? WHERE GuildID = ?", (flagmarathon, interaction.guild.id))
                changedSettings+=f"Marathon flag updated to {flagmarathon}\n"
        if marathonchance is not None:
            if marathonchance <= 0:
                errorString+=f"Marathon chance must be above 0.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET MarathonChance = ? WHERE GuildID = ?", (marathonchance, interaction.guild.id))
                changedSettings+=f"Marathon chance updated to {marathonchance}\n"
        if flagtwitteralt is not None:
            if flagtwitteralt not in [0, 1]:
                errorString+=f"Flag twitter alt must be 0 or 1 to represent off or on.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET FlagTwitterAlt = ? WHERE GuildID = ?", (flagtwitteralt, interaction.guild.id))
                changedSettings+=f"Twitter alt flag updated to {flagtwitteralt}\n"
        if twitteraltchance is not None:
            if twitteraltchance <= 0:
                errorString+=f"Twitter alt chance must be above 0.\n"
            else:
                games_curs.execute("UPDATE GoofsGaffs SET TwitterAltChance = ? WHERE GuildID = ?", (twitteraltchance, interaction.guild.id))
                changedSettings+=f"Twitter alt chance updated to {twitteraltchance}\n"
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        outstr=""
        if changedSettings!="":
            outstr+=f"Changes:\n{changedSettings}\n"
        if errorString!="":
            outstr+=f"Errors:\n{errorString}"
        if outstr=="":
            outstr="No changes made."
        await interaction.response.send_message(outstr)

#~~~~~~~~~~~~~~~~~~~~~AUCTION SETUP FUNCTION~~~~~~~~~~~~~~~~~~~~~#

class AuctionHouse(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="auction-house", description="PVP gambling")
    async def auction_house(self, interaction: discord.Interaction):
        await auction_house_command(interaction)


class RankedLobby(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="ranked-lobby", description="PVP gambling")
    @app_commands.choices(duration=[
        app_commands.Choice(name="long", value=60),
        app_commands.Choice(name="normal", value=30)
    ])
    async def ranked_lobby(self, interaction: discord.Interaction, duration: app_commands.Choice[int]=None):
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_conn.row_factory = sqlite3.Row
        games_curs = games_conn.cursor()
        games_curs.execute('''SELECT RankedDiceTokens FROM GamblingUserStats WHERE GuildID = ? AND UserID = ?''', (interaction.guild.id, interaction.user.id))
        row = games_curs.fetchone()
        if row is None or row['RankedDiceTokens'] < 1:
            await interaction.response.send_message("You do not have enough Ranked Dice Tokens to start a ranked lobby. You can earn Ranked Dice Tokens once a day automatically, or by answering a trivia question correctly.", ephemeral=True)
            games_curs.close()
            games_conn.close()
            return
        await interaction.response.send_message("Initializing Lobby...")
        msg = await interaction.original_response()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName) VALUES (?, ?, ?)''', (interaction.guild.id, interaction.user.id, "ranked-lobby"))
        games_conn.commit()
        games_curs.execute('''select GameState, ChannelID, MessageID from LiveRankedDiceMatches where GuildID = ? and (GameState = 0 or GameState = 1 or GameState = 2)''', (interaction.guild.id,))
        row = games_curs.fetchone()
        if row is not None:
            #edit msg to say a ranked match lobby is already active and where it is instead of sending a followup
            message_link = f"https://discord.com/channels/{interaction.guild.id}/{row['ChannelID']}/{row['MessageID']}"
            await msg.edit(content=f"A ranked match lobby is already active in this server located at {message_link}")
            await delete_later(message=msg,time=10)
            games_curs.close()
            games_conn.close()
            return
        games_curs.execute('''SELECT Season FROM RankedDiceGlobals WHERE Name = "Global"''')
        season= games_curs.fetchone()
        games_curs.execute('''INSERT INTO LiveRankedDiceMatches (GuildID, ChannelID, MessageID, Season) VALUES (?, ?, ?, ?)''', (interaction.guild.id, msg.channel.id, msg.id, season['Season']))
        games_conn.commit()
        games_curs.execute('''SELECT * FROM LiveRankedDiceMatches WHERE GuildID = ? AND ChannelID = ? AND MessageID = ?''', (interaction.guild.id, msg.channel.id, msg.id))
        myMatch= games_curs.fetchone()
        await asyncio.sleep(1)
        games_curs.execute('''SELECT * FROM LiveRankedDiceMatches WHERE GuildID = ? and (GameState = 0 or GameState = 1 or GameState = 2) order by TimeInitiated asc limit 1''', (interaction.guild.id,))
        topMatch= games_curs.fetchone()
        if myMatch['ID'] != topMatch['ID']:
            message_link = f"https://discord.com/channels/{interaction.guild.id}/{topMatch['ChannelID']}/{topMatch['MessageID']}"
            await msg.edit(content=f"A ranked match lobby is already active in this server located at {message_link}")
            await delete_later(message=msg,time=10)
            #delete the row i just created since another match is already active
            games_curs.execute('''DELETE FROM LiveRankedDiceMatches WHERE ID = ?''', (myMatch['ID'],))
            games_conn.commit()
            games_curs.close()
            games_conn.close()
            return
        view = discord.ui.View()
        view.add_item(JoinLobbyButton(match_id=myMatch['ID']))
        end_ts = int(time.time()) + 30   # 30 seconds from now
        countdown_tag = f"<t:{end_ts}:R>"
        await msg.edit(content=f"Lobby initialized.", view=view)
        await asyncio.sleep(.5)
        games_curs.execute('''UPDATE LiveRankedDiceMatches SET GameState = 1 WHERE ID = ?''', (myMatch['ID'],))
        games_conn.commit()
        #await asyncio.sleep(30)
        # RIGHT BEFORE "return"
        if duration is None:
            duration = 30
        else:
            duration = duration.value
        self.client.loop.create_task(lobby_countdown_task(
        interaction=interaction,
        match_id=myMatch["ID"],
        message=msg,
        guild_id=interaction.guild.id,
        duration=duration
        ))

        return

class JoinLobbyButton(discord.ui.Button):
    def __init__(self, match_id: int):
        super().__init__(label="Join Ranked Lobby", style=discord.ButtonStyle.primary)
        self.match_id = match_id

    async def callback(self, interaction: discord.Interaction):
        if await ButtonLockout(interaction):
            view = discord.ui.View()
            # games_conn=sqlite3.connect("games.db",timeout=10)
            # games_conn.row_factory = sqlite3.Row
            # games_curs = games_conn.cursor()
            # games_curs.execute('''SELECT Season from RankedDiceGlobals WHERE Name = "Global"''')
            # season = games_curs.fetchone()
            view.add_item(ModifierSelectMenu(match_id=self.match_id))
            await interaction.response.send_message("Select your lobby modifier!", ephemeral=True, view=view)
            return

class ModifierSelectMenu(discord.ui.Select):
    def __init__(self,  match_id: int):
        self.match_id = match_id
        options = [
            discord.SelectOption(label="♠️Call a spade a spade♠️", description="Roll 1 D20 and add 4 to the final value", value="spade"),
            discord.SelectOption(label="♦️Diamond in the rough♦️", description="Roll 2 D20 and take the higher result", value="diamond"),
            discord.SelectOption(label="♣️Math club♣️", description="Roll 2 D20, average them out, and add 4 to the total", value="club"),
            discord.SelectOption(label="♥️Heart of the cards♥️", description="Roll 1 D20. (Grants enhanced results when calculating MMR and rank changes)", value="heart"),
            discord.SelectOption(label="🃏Jokers wild🃏", description="Roll 3 D20, average 2 lowest, add between 3-8. Has dramatically increased mmr gains and losses", value="joker"),
            
        ]
        super().__init__(placeholder="Choose a modifier...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        for child in self.view.children:
            child.disabled = True
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_conn.row_factory = sqlite3.Row
        games_curs = games_conn.cursor()
        games_curs.execute('''SELECT GameState from LiveRankedDiceMatches WHERE ID = ?''', (self.match_id,))
        game_state = games_curs.fetchone()
        if game_state:
            if game_state['GameState'] != 1:
                await interaction.response.edit_message(content=f"Cannot join lobby. ",view=None)
                #await interaction.response.send_message(f"Lobby is already closed.", ephemeral=True)
                games_curs.close()
                games_conn.close()
                return
        else:
            await interaction.response.send_message("No game found with that ID.", ephemeral=True)
        games_curs.execute('''SELECT * FROM PlayerSkill WHERE UserID = ? and GuildID = ?''', (interaction.user.id, interaction.guild.id))
        player_skills = games_curs.fetchone()
        if not player_skills:
            games_curs.execute('''INSERT INTO PlayerSkill (UserID, GuildID) VALUES (?, ?)''', (interaction.user.id, interaction.guild.id))
            games_conn.commit()
            games_curs.execute('''SELECT * FROM PlayerSkill WHERE UserID = ? and GuildID = ?''', (interaction.user.id, interaction.guild.id))
            player_skills = games_curs.fetchone()
        games_curs.execute('''INSERT INTO LiveRankedDicePlayers (MatchID, UserID, Modifier, StartingSkillMu, StartingSkillSigma, StartingRank) VALUES (?, ?, ?, ?, ?, ?)''', (self.match_id, interaction.user.id, self.values[0], player_skills['Mu'], player_skills['Sigma'], player_skills['Rank']))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        await interaction.response.edit_message(content=f"You have joined the lobby and selected {self.values[0]}!",view=self.view)

class jokeButton(discord.ui.Button):
    def __init__(self):
        super().__init__(label="Rig match (Admin only)", style=discord.ButtonStyle.red)

    async def callback(self, interaction: discord.Interaction):
        if interaction.user.id != 100344687029665792:
            await interaction.response.send_message("Not for you.", ephemeral=True)
            return
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_conn.row_factory = sqlite3.Row
        games_curs = games_conn.cursor()
        games_curs.execute('''UPDATE RankedDiceGlobals SET RiggedJoke = 0 WHERE Name = "Global"''')
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        return

async def lobby_countdown_task(interaction, match_id, message, guild_id, duration=30):
    start_time = time.time()
    timeout = duration  # seconds

    while True:
        elapsed = time.time() - start_time
        if elapsed >= timeout:
            break  # stop updating

        # Pull player list
        games_conn = sqlite3.connect("games.db")
        games_conn.row_factory = sqlite3.Row
        games_curs = games_conn.cursor()

        games_curs.execute('''SELECT UserID, Modifier FROM LiveRankedDicePlayers WHERE MatchID = ?''',(match_id,))
        players = games_curs.fetchall()

        

        try:
        # Format lobby text
            names = []
            isOwnerInLobby = False
            for p in players:
                user = message.guild.get_member(int(p["UserID"]))
                if user:
                    if int(p['UserID']) == 100344687029665792:
                        isOwnerInLobby = True
                    games_curs.execute('''SELECT Rank, ProvisionalGames FROM PlayerSkill WHERE GuildID = ? AND UserID = ?''',(guild_id, p['UserID']))
                    player_skill = games_curs.fetchone()
                    if player_skill['ProvisionalGames'] > 0:
                        names.append(f"• {user.display_name}")# — `{p['Modifier']}`
                    else:
                        rankStr= await rank_number_to_rank_name(player_skill['Rank'])
                        names.append(f"• {user.display_name} (Rank: {rankStr})")# — `{p['Modifier']}`

            player_block = "\n".join(names) if names else "*No players yet*"
            view = discord.ui.View()
            view.add_item(JoinLobbyButton(match_id=match_id))
            games_curs.execute('''SELECT RiggedJoke from RankedDiceGlobals WHERE Name = "Global"''')
            riggedJokeRow = games_curs.fetchone()
            riggedJoke = riggedJokeRow['RiggedJoke']
            if isOwnerInLobby and riggedJoke==1:
                view.add_item(jokeButton())
            remaining = int(timeout - elapsed)
            timestamp = f"<t:{int(time.time()) + remaining}:R>"
            await message.edit(content=f"**Ranked Lobby**\nPlayers:\n{player_block}\n\nLobby closes {timestamp}", view=view)

            await asyncio.sleep(2)  # update every 2 seconds
        except Exception as e:
            print(f"Error updating lobby message: {e}")
            #set gamestate to -1
            games_curs.execute('''UPDATE LiveRankedDiceMatches SET GameState = -1 WHERE ID = ?''',(match_id,))
            games_conn.commit()
            games_curs.close()
            games_conn.close()
            return


    games_curs.execute('''UPDATE LiveRankedDiceMatches SET GameState = 2 WHERE ID = ?''',(match_id,))
    games_conn.commit()
    

    await message.edit(content="⏳ Lobby closed! Rolling soon…", view=None)
    await asyncio.sleep(2)

#~~~~~~~~~~~~~~~~~~~~~~LOBBY CLOSED START ROLLING~~~~~~~~~~~~~~~~~~~~~#

#~~~~~~~~~~~~~~~~~~~~~~NAME SETUP~~~~~~~~~~~~~~~~~~~~~#

    games_curs.execute('''SELECT UserID, Modifier FROM LiveRankedDicePlayers WHERE MatchID = ? order by random()''', (match_id,))
    players = games_curs.fetchall()
    entries = []
    rolls = {}
    for p in players:
        roll = await user_rolls(p['Modifier'])
        rolls[p['UserID']] = roll
        games_curs.execute('''UPDATE LiveRankedDicePlayers SET RollResult = ? WHERE MatchID = ? AND UserID = ?''', (roll, match_id, p['UserID']))
        games_conn.commit()
    for p in players:
        user = message.guild.get_member(int(p["UserID"]))
        if user:
            entries.append(f"• {user.display_name} —")#— `{p['Modifier']}` 

    player_block = "\n".join(entries) if entries else "*No players yet*"
    await message.edit(content=f"**Ranked Match Players**\n{player_block}\n\nRolling now…",)
    await asyncio.sleep(1)
    print("a")
    #check to see if the lobby is empty
    games_curs.execute('''SELECT COUNT(*) as PlayerCount FROM LiveRankedDicePlayers WHERE MatchID = ?''', (match_id,))
    row = games_curs.fetchone()
    if row['PlayerCount'] == 0 or row['PlayerCount'] == 1:
        await message.edit(content="Not enough entrants in lobby. Cancelling match...")
        await delete_later(message=message,time=10)
        games_curs.execute('''DELETE FROM LiveRankedDiceMatches WHERE ID = ?''', (match_id,))
        games_conn.commit()
        games_curs.execute('''DELETE FROM LiveRankedDicePlayers WHERE MatchID = ?''', (match_id,))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        return
#~~~~~~~~~~~~~~~~~~~~~~~~~~~REVEAL ROLLS ONE AT A TIME~~~~~~~~~~~~~~~~~~~~~~~~~~~#
    for i, p in enumerate(players):
        await asyncio.sleep(1)
        user = message.guild.get_member(int(p["UserID"]))
        if not user:
            continue
        roll = rolls.get(p['UserID'])
        entries[i] = f"• {user.display_name} — **{roll}**"#— `{p['Modifier']}` 
        updated_player_block = "\n".join(entries)
        await message.edit(content=f"**Ranked Match Players**\n{updated_player_block}\n\nRolling now…")
    await asyncio.sleep(3)
    print("b")
    
    #Take the token
    print("c")
    games_curs.execute('''UPDATE GamblingUserStats SET RankedDiceTokens = RankedDiceTokens - 1 WHERE UserID = ? AND GuildID = ?''', (interaction.user.id, guild_id))
    games_conn.commit()
    #order the players by their roll result descending
    games_curs.execute('''SELECT UserID, Modifier, RollResult FROM LiveRankedDicePlayers WHERE MatchID = ? ORDER BY RollResult DESC''', (match_id,))
    ordered_players = games_curs.fetchall()
    print("d")
    currentPlacement=1
    lastRoll=None
    placementDict={}
    for p in ordered_players:
        if lastRoll is None:
            placementDict[p['UserID']] = currentPlacement
            lastRoll = p['RollResult']
        else:
            if p['RollResult'] == lastRoll:
                placementDict[p['UserID']] = currentPlacement
            else:
                currentPlacement += 1
                placementDict[p['UserID']] = currentPlacement
                lastRoll = p['RollResult']
        games_curs.execute('''UPDATE LiveRankedDicePlayers SET FinalPosition = ? WHERE MatchID = ? AND UserID = ?''', (placementDict[p['UserID']], match_id, p['UserID']))
        games_conn.commit()
    games_curs.execute('''SELECT ID, UserID, Modifier, FinalPosition, StartingSkillMu as Mu, StartingSkillSigma as Sigma, StartingRank as Rank FROM LiveRankedDicePlayers WHERE MatchID = ? ORDER BY FinalPosition ASC''', (match_id,))
    final_players = games_curs.fetchall()
    print("e")
    #~~~~~~~~~~~~~~~~~~~~~~TRUESKILL CALCULATION~~~~~~~~~~~~~~~~~~~~~#
    games_curs.execute('''SELECT * FROM RankedDiceGlobals''')
    ranked_globals = games_curs.fetchone()
    result_entries = [dict(row) for row in final_players]
    ts_env = trueskill.TrueSkill(mu=ranked_globals['Mu'], sigma=ranked_globals['Sigma'], beta=ranked_globals['Beta'], tau=ranked_globals['Tau'])
    ratings = [ts_env.Rating(mu=player['Mu'], sigma=player['Sigma']) for player in result_entries]
    teams = [[rating] for rating in ratings]
    ranks = [player['FinalPosition']-1 for player in result_entries]
    print("f")
    try:
        new_ratings = trueskill.rate(rating_groups=teams, ranks=ranks)
    except Exception as e:
        print(f"Error initializing TrueSkill environment: {e}")
        await message.edit(content="An error occurred while calculating rankings. Please try again later.")
        #change the gamestate to -1
        games_curs.execute('''UPDATE LiveRankedDiceMatches SET GameState = -1 WHERE ID = ?''', (match_id,))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        return
    print("g")
    for i, player in enumerate(result_entries):
        player['EndSkillMu'] = new_ratings[i][0].mu
        player['EndSkillSigma'] = new_ratings[i][0].sigma
    for player in result_entries:
        games_curs.execute('''SELECT ProvisionalGames FROM PlayerSkill WHERE UserID = ? AND GuildID = ?''', (player['UserID'], guild_id))
        row = games_curs.fetchone()
        provisional_games_left = row['ProvisionalGames'] if row else 0
        targetRank= mu_to_target_rank(player['EndSkillMu'])
        if provisional_games_left > 0:
            # If there are provisional games left, use the target rank
            targetRank = targetRank if targetRank < 25 else 25
            #player['EndSkillMu'] = player['EndSkillMu'] if player['EndSkillMu'] < 30 else 30
            newRank= targetRank
        else:
            # If no provisional games left, use the end rank
            newRank= update_visible_rank(player['Rank'], targetRank)
        winCount=0
        lossCount=0
        print("h")
        muDiff= player['EndSkillMu'] - player['Mu']
        if player['Modifier'] == 'heart':
            if muDiff > 0:
                muDiff *= 1+float(ranked_globals['HeartBoostWin'])  # Increase MMR gain by 25%
            else:
                muDiff *= 1-float(ranked_globals['HeartBoostLose'])  # Decrease MMR loss by 25%
            player['EndSkillMu'] = player['Mu'] + muDiff
        elif player['Modifier'] == 'joker':
            if muDiff > 0:
                muDiff *= 1+float(ranked_globals['JokerBoostWin'])  # Increase MMR gain by 50%
            else:
                muDiff *= 1+float(ranked_globals['JokerBoostLose'])  # Decrease MMR loss by 50%
            player['EndSkillMu'] = player['Mu'] + muDiff
        print("i")
        if player['Rank'] < 20:
            if muDiff > 0:
                muDiff *= 1+float(ranked_globals['SubDiamondBoostWin'])  # Increase MMR gain by 5%
            else:
                muDiff *= 1-float(ranked_globals['SubDiamondBoostLose'])  # Decrease MMR loss by 5%
            player['EndSkillMu'] = player['Mu'] + muDiff
        print("j")
        if muDiff > 0:
            winCount=1
            rankDiff= newRank - player['Rank']
            if rankDiff < 0:
                newRank= player['Rank']
        else:
            lossCount=1
            rankDiff= newRank - player['Rank']
            if rankDiff > 0:
                newRank= player['Rank']
        if player['EndSkillMu'] > 41:
            player['EndSkillMu'] = 41
        try:
            games_curs.execute('''UPDATE PlayerSkill SET Mu = ?, Sigma = max(?, 4), Rank = ?, ProvisionalGames = max(0, ProvisionalGames - 1), GamesPlayed = GamesPlayed + 1, WinCount = WinCount + ?, LossCount = LossCount + ?, SeasonalGamesPlayed = SeasonalGamesPlayed + 1, SeasonalWinCount = SeasonalWinCount + ?, SeasonalLossCount = SeasonalLossCount + ?, LastPlayed = ? WHERE UserID = ? AND GuildID = ?''', (player['EndSkillMu'], player['EndSkillSigma'], newRank, winCount, lossCount, winCount, lossCount, datetime.now().strftime('%Y-%m-%d %H:%M:%S'), player['UserID'], guild_id))
            games_conn.commit()
            games_curs.execute('''SELECT Modifier, RollResult, StartingRank FROM LiveRankedDicePlayers WHERE MatchID = ? AND UserID = ?''', (match_id, player['UserID']))
            player_data = games_curs.fetchone()
            await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="GamesPlayed")
            await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="SeasonalGamesPlayed")
            if winCount == 1:
                await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="WinCount")
                await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="SeasonalWinCount")
                await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="FirstPlaceFinishes1v1")
                await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="FirstPlaceFinishesLargeLobby")
                if player_data['Modifier'] == 'heart':
                    await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="WinsHeart")
                    if player_data['RollResult'] == 20:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="PerfectRollHeart")
                    elif player_data['RollResult'] == 1:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="MinRollHeart")
                elif player_data['Modifier'] == 'spade':
                    await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="WinsSpade")
                    if player_data['RollResult'] == 25:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="PerfectRollSpade")
                    elif player_data['RollResult'] == 6:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="MinRollSpade")
                elif player_data['Modifier'] == 'diamond':
                    await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="WinsDiamond")
                    if player_data['RollResult'] == 20:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="PerfectRollDiamond")
                    elif player_data['RollResult'] == 1:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="MinRollDiamond")
                elif player_data['Modifier'] == 'club':
                    await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="WinsClub")
                    if player_data['RollResult'] == 25:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="PerfectRollClub")
                    elif player_data['RollResult'] == 6:
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="MinRollClub")
                if player_data['StartingRank'] > 40:
                    await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="D20Wins")
                    if player_data['Modifier'] == 'heart':
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="D20HeartWins")
                    elif player_data['Modifier'] == 'spade':
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="D20SpadeWins")
                    elif player_data['Modifier'] == 'diamond':
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="D20DiamondWins")
                    elif player_data['Modifier'] == 'club':
                        await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="D20ClubWins")
            if lossCount == 1:
                await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="LossCount")
                await achievementTrigger(guildID=guild_id, userID=player['UserID'], eventType="SeasonalLossCount")
        except Exception as e:
            print(f"Error updating PlayerSkill for UserID {player['UserID']}: {e}")
            await message.edit(content="An error occurred while updating player skills. Please try again later.")
            #change the gamestate to -1
            games_curs.execute('''UPDATE LiveRankedDiceMatches SET GameState = -1 WHERE ID = ?''', (match_id,))
            games_conn.commit()
            games_curs.close()
            games_conn.close()
            return
        print("k")
        games_curs.execute('''UPDATE LiveRankedDicePlayers SET EndSkillMu = ?, EndSkillSigma = max(?, 3), EndRank = ? WHERE MatchID = ? AND UserID = ?''', (player['EndSkillMu'], player['EndSkillSigma'], newRank, match_id, player['UserID']))
        games_conn.commit()
        #edit the message to show the final results with MMR and rank changes
    print("Final Results:")
    try:
        games_curs.execute('''SELECT UserID, FinalPosition, StartingSkillMu, EndSkillMu, StartingRank, EndRank, RollResult FROM LiveRankedDicePlayers WHERE MatchID = ? ORDER BY FinalPosition ASC''', (match_id,))
        final_players_2 = games_curs.fetchall()
        result_entries_2 = [dict(row) for row in final_players_2]
        result_lines = []
        print(f"result_entries: {result_entries_2}")
    
        for player in result_entries_2:
            user = message.guild.get_member(int(player["UserID"]))
            if user:
                mmr_change = player['EndSkillMu'] - player['StartingSkillMu']
                rank_change = player['EndRank'] - player['StartingRank']
                mmr_change_str = f"{mmr_change:+.2f}"
                rank_change_str = f"{rank_change:+.2f}"
                oldRankName = await rank_number_to_rank_name(player['StartingRank'])
                newRankName = await rank_number_to_rank_name(player['EndRank'])
                games_curs.execute('''SELECT ProvisionalGames FROM PlayerSkill WHERE UserID = ? AND GuildID = ?''', (player['UserID'], guild_id))
                row = games_curs.fetchone()
                provisional_games_left = row['ProvisionalGames'] if row else 0
                if provisional_games_left > 0:
                    rank_change_str = f"Provisional Games {10-provisional_games_left}/10 completed"
                    result_lines.append(f"• {user.display_name} — Roll: {player['RollResult']} Position: **{player['FinalPosition']}** — Rank: ({rank_change_str})")
                else:
                    result_lines.append(f"• {user.display_name} — Roll: {player['RollResult']} — Position: **{player['FinalPosition']}** — Rank: {oldRankName} → {newRankName} ({rank_change_str})")
    except Exception as e:
        print(f"Error generating final results: {e}")
        await message.edit(content="An error occurred while generating final results. Please try again later.")
        #change the gamestate to -1
        games_curs.execute('''UPDATE LiveRankedDiceMatches SET GameState = -1 WHERE ID = ?''', (match_id,))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        return
    print("sas")
    final_result_block = "\n".join(result_lines)
    await message.edit(content=f"**Ranked Match Results**\n{final_result_block}",)
    print("done")
    games_curs.execute('''UPDATE LiveRankedDiceMatches SET GameState = 3 WHERE ID = ?''', (match_id,))
    games_conn.commit()
    await delete_later(message=message,time=30)
    games_curs.close()
    games_conn.close()



def mu_to_target_rank(mu):
    # Example: scale MMR into your 1–60 rank system (20 bronze→plat + 40 diamond)
    # Adjust min/max as needed
    min_mu = 15
    max_mu = 41  # pick appropriate scaling
    max_rank = 41
    min_rank = 1
    # linear scaling
    rank = (mu - min_mu) / (max_mu - min_mu) * (max_rank - min_rank) + min_rank
    return max(min(rank, max_rank), min_rank)

def update_visible_rank(current_rank, target_rank, smoothing=0.35):
    """
    Move the shown rank fractionally toward the target.
    smoothing=0.35 → moves 35% of the gap each update
    """
    return current_rank + (target_rank - current_rank) * smoothing



async def user_rolls(modifier:str):
    games_conn=sqlite3.connect("games.db",timeout=10)
    games_conn.row_factory = sqlite3.Row
    games_curs = games_conn.cursor()
    games_curs.execute('''SELECT Season from RankedDiceGlobals where Name = "Global"''')
    season = games_curs.fetchone()
    roll = random.randint(1, 20)
    if modifier == "spade":
        if season['Season'] == 0:
            roll += 5
        else:
            roll += 4
    elif modifier == "diamond":
        roll2 = random.randint(1, 20)
        roll = max(roll, roll2)
    elif modifier == "club":
        roll2 = random.randint(1, 20)
        if season['Season'] == 0:
            roll = int(((roll + roll2) / 2) + 5)
        else:
            roll = ((roll + roll2) / 2) + 4
            if roll == int(roll):
                roll = int(roll)
    elif modifier == "heart":
        pass  # no change to roll, but may affect MMR later
    elif modifier == "joker":
        roll2 = random.randint(1, 20)
        roll3 = random.randint(1, 20)
        low_rolls = sorted([roll, roll2, roll3])[:2]
        roll = int((low_rolls[0] + low_rolls[1]) / 2)
        roll += random.randint(3, 8)
    return roll


class ModifierSelectMenuS1(discord.ui.Select):
    def __init__(self,  match_id: int):
        self.match_id = match_id
        options = [
            discord.SelectOption(label="♠️Call a spade a spade♠️", description="Roll 1 D20 and add 5 to the final value", value="spade"),
            discord.SelectOption(label="♦️Diamond in the rough♦️", description="Roll 2 D20 and take the higher result", value="diamond"),
            discord.SelectOption(label="♣️Math club♣️", description="Roll 2 D20, average them out, and add 5 to the total", value="club"),
            discord.SelectOption(label="♥️Heart of the cards♥️", description="Roll 1 D20. (Grants enhanced results when calculating MMR and rank changes)", value="heart"),
            discord.SelectOption(label="🃏Jokers wild🃏", description="Roll 3 D20, average 2 lowest, add between 3-8. Has dramatically increased mmr gains and losses", value="joker"),
            
        ]
        super().__init__(placeholder="Choose a modifier...", min_values=1, max_values=1, options=options)

    async def callback(self, interaction: discord.Interaction):
        for child in self.view.children:
            child.disabled = True
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_conn.row_factory = sqlite3.Row
        games_curs = games_conn.cursor()
        games_curs.execute('''SELECT GameState from LiveRankedDiceMatches WHERE ID = ?''', (self.match_id,))
        game_state = games_curs.fetchone()
        if game_state:
            if game_state['GameState'] != 1:
                await interaction.response.edit_message(content=f"Cannot join lobby. ",view=None)
                #await interaction.response.send_message(f"Lobby is already closed.", ephemeral=True)
                games_curs.close()
                games_conn.close()
                return
        else:
            await interaction.response.send_message("No game found with that ID.", ephemeral=True)
        games_curs.execute('''SELECT * FROM PlayerSkill WHERE UserID = ? and GuildID = ?''', (interaction.user.id, interaction.guild.id))
        player_skills = games_curs.fetchone()
        if not player_skills:
            games_curs.execute('''INSERT INTO PlayerSkill (UserID, GuildID) VALUES (?, ?)''', (interaction.user.id, interaction.guild.id))
            games_conn.commit()
            games_curs.execute('''SELECT * FROM PlayerSkill WHERE UserID = ? and GuildID = ?''', (interaction.user.id, interaction.guild.id))
            player_skills = games_curs.fetchone()
        games_curs.execute('''INSERT INTO LiveRankedDicePlayers (MatchID, UserID, Modifier, StartingSkillMu, StartingSkillSigma, StartingRank) VALUES (?, ?, ?, ?, ?, ?)''', (self.match_id, interaction.user.id, self.values[0], player_skills['Mu'], player_skills['Sigma'], player_skills['Rank']))
        games_conn.commit()
        games_curs.close()
        games_conn.close()
        await interaction.response.edit_message(content=f"You have joined the lobby and selected {self.values[0]}!",view=self.view)

class DDTest(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    @app_commands.command(name="ddtest")
    async def ddtest(self, interaction: discord.Interaction):
        #check if user is me
        if interaction.user.id != 100344687029665792:
            await interaction.response.send_message("Not for you.", ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        await generate_yesterdays_doku_data(self=self,interaction=interaction)
        await interaction.followup.send("Done.")
        logging.info(f"DDTest command used by {interaction.user.id} in guild {interaction.guild.id} has completed.")

class PageSelect(discord.ui.Select):
    def __init__(self, picker, chunk):
        # opts = [discord.SelectOption(label=l[:100], value=v, default=(v == picker.selected))
        #         for l, v in chunk]
        opts = [discord.SelectOption(label=item[0][:100], value=item[1],
                                emoji=(item[2] if len(item) > 2 else None),
                                default=(item[1] == picker.selected))
        for item in chunk]
        firstName=chunk[0][0]
        lastName=chunk[-1][0]
        super().__init__(placeholder=f"Select... (page {picker.page + 1}/{picker.last_page + 1}) [{firstName} - {lastName}]",
                         min_values=1, max_values=1, options=opts, row=0)
        self.picker = picker

    async def callback(self, interaction: discord.Interaction):
        self.picker.selected = self.values[0]      # remember it, don't act on it
        self.picker.refresh()                      # re-render so Go/Image enable
        await interaction.response.edit_message(view=self.picker)


class PagedPicker(discord.ui.View):
    PAGE_SIZE = 25

    def __init__(self, options, timeout=300):
        super().__init__(timeout=timeout)
        self.options = options                     # list of (label, value)
        self.page, self.selected, self.select = 0, None, None
        self.last_page = max(0, (len(options) - 1) // self.PAGE_SIZE)
        self.refresh()

    async def on_go(self, interaction, value, label):
        raise NotImplementedError                  # each step overrides this

    async def on_image(self, interaction, value):
        await interaction.response.send_message("No image yet.", ephemeral=True)

    def refresh(self):
        if self.select:
            self.remove_item(self.select)
        start = self.page * self.PAGE_SIZE
        self.select = PageSelect(self, self.options[start:start + self.PAGE_SIZE])
        self.add_item(self.select)
        self.prev_btn.disabled = self.page == 0
        self.next_btn.disabled = self.page == self.last_page
        self.go_btn.disabled = self.selected is None
        #self.image_btn.disabled = self.selected is None or self.on_image is None
        self.image_btn.disabled = self.selected is None

    @discord.ui.button(label="◀ Prev", style=discord.ButtonStyle.secondary, row=1)
    async def prev_btn(self, interaction: discord.Interaction, button):
        self.page -= 1
        self.selected = None                       # a pick on a hidden page would be confusing
        self.refresh()
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Next ▶", style=discord.ButtonStyle.secondary, row=1)
    async def next_btn(self, interaction: discord.Interaction, button):
        self.page += 1
        self.selected = None
        self.refresh()
        await interaction.response.edit_message(view=self)

    @discord.ui.button(label="Go", style=discord.ButtonStyle.green, row=1)
    async def go_btn(self, interaction: discord.Interaction, button):
        label = next(o[0] for o in self.options if o[1] == self.selected)
        await self.on_go(interaction, self.selected, label)

    @discord.ui.button(label="Show image", style=discord.ButtonStyle.primary, row=1)
    async def image_btn(self, interaction: discord.Interaction, button):
        await self.on_image(interaction, self.selected)


class Poke2Poke(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    @app_commands.command(name="poke2poke")
    async def poke2poke(self, interaction: discord.Interaction):
        #check if user is me
        # if interaction.user.id != 100344687029665792 and interaction.user.id != 865331164646342724:
        #     await interaction.response.send_message("Not for you.", ephemeral=True)
        #     return
        await interaction.response.defer(ephemeral=True, thinking=True)
        view = discord.ui.View()
        #check if the user is allowed to start the game by seeing if the user has an existing match at each of the 3 difficulty levels in the pathtracker table from today
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        gamesDB_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName) VALUES (?, ?, ?)''', (interaction.guild.id, interaction.user.id, "poke2poke"))
        gamesDB_conn.commit()
        today = datetime.today().date()
        print(f"Checking existing matches for user {interaction.user.id} in guild {interaction.guild.id} on {today}")
        gamesDB_curs.execute('''SELECT * FROM P2P_PathTracker WHERE UserID = ? AND DATE(StartedAt) = ?''', (interaction.user.id, today))
        existing_matches = gamesDB_curs.fetchall()
        gamesDB_curs.execute('''SELECT GameStatus FROM P2P_DailyMasterList WHERE DATE(Date) = ? AND Difficulty = ?''', (today, 1))
        easyGameStatus = gamesDB_curs.fetchone()
        gamesDB_curs.execute('''SELECT GameStatus FROM P2P_DailyMasterList WHERE DATE(Date) = ? AND Difficulty = ?''', (today, 2))
        mediumGameStatus = gamesDB_curs.fetchone()
        gamesDB_curs.execute('''SELECT GameStatus FROM P2P_DailyMasterList WHERE DATE(Date) = ? AND Difficulty = ?''', (today, 3))
        hardGameStatus = gamesDB_curs.fetchone()
        print(f"Existing matches: {existing_matches}")
        gamesDB_curs.close()
        gamesDB_conn.close()
        view.add_item(StartP2PButton(difficulty=0))
        matches=[]
        for existing_match in existing_matches:
            matches.append(existing_match['Difficulty'])
        #and make sure that the GameStatus for this difficulty is not "Closed"
        if easyGameStatus is not None and 1 not in matches and easyGameStatus['GameStatus'] != "Closed": 
            view.add_item(StartP2PButton(difficulty=1))
        else:
            view.add_item(StartP2PButton(difficulty=1, status="red"))
            #view.children[-1].disabled = True
            #view.children[-1].style = discord.ButtonStyle.red
        if mediumGameStatus is not None and 2 not in matches and mediumGameStatus['GameStatus'] != "Closed":
            view.add_item(StartP2PButton(difficulty=2))
        else:
            view.add_item(StartP2PButton(difficulty=2, status="red"))
        if hardGameStatus is not None and 3 not in matches and hardGameStatus['GameStatus'] != "Closed":
            view.add_item(StartP2PButton(difficulty=3))
        else:
            view.add_item(StartP2PButton(difficulty=3, status="red"))
        embed = discord.Embed(
            title="Poke2Poke Game",
            description="starting...",
            color=discord.Color.green()
        )
        view.add_item(HelpButton())
        await interaction.followup.send(embed=embed, view=view)
        logging.info(f"Poke2Poke command used by {interaction.user.id} in guild {interaction.guild.id} has completed.")

class StartP2PButton(discord.ui.Button):
    def __init__(self, difficulty, status="green"):
        super().__init__(label="test", style=discord.ButtonStyle.green)
        self.status = status
        if self.status == "red":
            self.style = discord.ButtonStyle.red
            self.disabled = True
        elif self.status == "green":
            self.style = discord.ButtonStyle.green
        self.difficulty = difficulty
        if self.difficulty == 1:
            self.label = "Easy"
        elif self.difficulty == 2:
            self.label = "Medium"
        elif self.difficulty == 3:
            self.label = "Hard"
        elif self.difficulty == 0:
            self.label = "Practice"
        
        

    async def callback(self, interaction: discord.Interaction):
        # Start the Poke2Poke game with the selected Pokémon IDs

        start=0
        end=0
        lifelines = []
        lifeline_uses = 0
        userID=interaction.user.id
        stepCount=0
        if self.difficulty == 0:
            p2c, members = load_graph()
            tiers = load_tiers()
            lifeline_names = {cid: name for name, (cid, tier) in tiers.items() if tier == 1}
            gamesDB_conn = sqlite3.connect("games.db")
            gamesDB_curs = gamesDB_conn.cursor()
            names = dict((row[0], row[1]) for row in gamesDB_curs.execute('SELECT "PokeID", "Name" FROM P2P_Pokemon'))
            parSteps=-1
            escape=0
            while escape == 0:
                a, b = random.sample(list(p2c), 2)
                #print(f"{names[a]} -> {names[b]}")
                row = make_daily_row(self.difficulty, tiers, start=a, target=b)
                altRow = make_daily_row(3, tiers, start=a, target=b)
                rules = Rules(row, tiers)
                altRules = Rules(altRow, tiers)
                lifelines = [lifeline_names[i] for i in json.loads(row["Lifelines"])]
                lifelines_list = []
                for lifeline in lifelines:
                    gamesDB_curs.execute('''SELECT ID FROM P2P_ConnectorInfo WHERE Name = ?''', (lifeline,))
                    lifeline_id = gamesDB_curs.fetchone()
                    if lifeline_id:
                        lifelines_list.append(lifeline_id[0])
                lifelines = lifelines_list
                lifeline_uses = -1 if rules.infinite else rules.budget
                #check if shortest_steps is none
                analysis = analyze(a, b, p2c, members, rules, max_steps=MAX_STEPS)
                altAnalysis = analyze(a, b, p2c, members, altRules, max_steps=MAX_STEPS)
                if altAnalysis["shortest_steps"] is not None:
                    escape = 1
                    parSteps = altAnalysis["shortest_steps"]
                if escape == 1:
                    start = a
                    end = b
            gamesDB_curs.close()
            gamesDB_conn.close()
        else:
            gamesdb_conn=sqlite3.connect("games.db",timeout=10)
            gamesdb_conn.row_factory = sqlite3.Row
            gamesdb_curs = gamesdb_conn.cursor()
            #get todays game info for the current difficulty
            gamesdb_curs.execute('''SELECT StartID, TargetID, Lifelines, LifelineUses, ShortestSteps FROM P2P_DailyMasterList WHERE Difficulty = ? AND Date = ?''', (self.difficulty, datetime.today().date().isoformat()))
            todays_game = gamesdb_curs.fetchone()
            start = todays_game['StartID']
            end = todays_game['TargetID']
            lifelines = json.loads(todays_game['Lifelines'])
            lifeline_uses = todays_game['LifelineUses']
            parSteps = todays_game['ShortestSteps']
            gamesdb_curs.close()
            gamesdb_conn.close()
        gamesdb_conn=sqlite3.connect("games.db",timeout=10)
        gamesdb_conn.row_factory = sqlite3.Row
        gamesdb_curs = gamesdb_conn.cursor()
        gamesdb_curs.execute('''SELECT Name FROM P2P_Pokemon WHERE PokeID = ?''', (start,))
        pokemon_names = gamesdb_curs.fetchall()
        gamesdb_curs.execute('''SELECT Name FROM P2P_Pokemon WHERE PokeID = ?''', (end,))
        pokemon_names += gamesdb_curs.fetchall()
        print(type(lifelines), lifelines, type(lifeline_uses), lifeline_uses)
        gamesdb_curs.execute('''INSERT INTO P2P_PathTracker (UserID, GuildID, Difficulty, StartID, TargetID, StepCount, LifelinesAvaliable, LifelineUsesLeft) VALUES (?, ?, ?, ?, ?, ?, ?, ?)''', (userID, interaction.guild.id, self.difficulty, start, end, stepCount, json.dumps(lifelines), lifeline_uses))
        gamesdb_conn.commit()
        #then get the ID of the row we just inserted
        path_id = gamesdb_curs.lastrowid
        gamesdb_curs.execute('''SELECT LifelinesAvaliable, LifelineUsesLeft FROM P2P_PathTracker WHERE ID = ?''', (path_id,))
        lifelines_available = gamesdb_curs.fetchone()
        lifeline_uses_left = lifelines_available['LifelineUsesLeft']
        lifelines_available = json.loads(lifelines_available['LifelinesAvaliable'])
        
        lifelines_list = []
        if lifelines_available:
            for lifeline in lifelines_available:
                gamesdb_curs.execute('''SELECT Name FROM P2P_ConnectorInfo WHERE ID = ?''', (lifeline,))
                lifeline_name = gamesdb_curs.fetchone()
                if lifeline_name:
                    lifelines_list.append(lifeline_name['Name'])
        lifeline_text = ", ".join(lifelines_list) if lifelines_list else "None"
        gamesdb_curs.close()
        gamesdb_conn.close()
        #await interaction.followup.send(f"Randomly selected Pokémon: {pokemon_names[0]['Name']} and {pokemon_names[1]['Name']}")
        view = discord.ui.View()
        view.add_item(FirstPoke(pokemon_id=start, poke_name=pokemon_names[0]['Name'], target_id=end, target_name=pokemon_names[1]['Name'], path_id=path_id))
        view.add_item(FirstPoke(pokemon_id=end, poke_name=pokemon_names[1]['Name'], target_id=start, target_name=pokemon_names[0]['Name'], path_id=path_id))
        view.add_item(StartHintButton(startPokeID=start, endPokeID=end, startPokeName=pokemon_names[0]['Name'], endPokeName=pokemon_names[1]['Name']))
        embed = discord.Embed(
            title="Poke2Poke Game",
            description=f"{pokemon_names[0]['Name']} <--> {pokemon_names[1]['Name']}\nPar Steps: {parSteps}",
            color=discord.Color.green()
        )
        #if lifeline_uses_left is not None and lifeline_uses_left > 0:
        embed.add_field(name="Lifelines", value=lifeline_text, inline=False)
        await interaction.response.edit_message(embed=embed, view=view)
        logging.info(f"Poke2Poke command used by {interaction.user.id} in guild {interaction.guild.id} has completed.")

class StartHintButton(discord.ui.Button):
    def __init__(self, startPokeID: int, endPokeID: int, startPokeName: str, endPokeName: str):
        super().__init__(label="Free Start Hint", style=discord.ButtonStyle.blurple)
        self.startPokeID = startPokeID
        self.endPokeID = endPokeID
        self.startPokeName = startPokeName
        self.endPokeName = endPokeName

    async def callback(self, interaction: discord.Interaction):
        games_conn = sqlite3.connect("games.db", timeout=10)
        games_conn.row_factory = sqlite3.Row
        games_curs = games_conn.cursor()
        games_curs.execute('''SELECT c.Type, c.Name
                      FROM P2P_Connectors c
                      JOIN P2P_ConnectorInfo ci ON lower(ci.Name) = lower(c.Type)
                      WHERE ci.Tier = 0
                        AND c.Visibility = 1
                        AND EXISTS (SELECT 1 FROM json_each(c.ConnectionList) j
                                    WHERE j.value = ?)
                      GROUP BY c.Type, c.Name
                      ORDER BY (MIN(c.ID) * ((CAST(strftime('%Y%j', 'now', 'localtime') AS INTEGER) * 2654435761) % 2147483647)) % 2147483647,
                               MIN(c.ID)
                      LIMIT 3''', (self.startPokeID,))
        connectorsStart = games_curs.fetchall()
        games_curs.execute('''SELECT c.Type, c.Name
                      FROM P2P_Connectors c
                      JOIN P2P_ConnectorInfo ci ON lower(ci.Name) = lower(c.Type)
                      WHERE ci.Tier = 0
                        AND c.Visibility = 1
                        AND EXISTS (SELECT 1 FROM json_each(c.ConnectionList) j
                                    WHERE j.value = ?)
                      GROUP BY c.Type, c.Name
                      ORDER BY (MIN(c.ID) * ((CAST(strftime('%Y%j', 'now', 'localtime') AS INTEGER) * 2654435761) % 2147483647)) % 2147483647,
                               MIN(c.ID)
                      LIMIT 3''', (self.endPokeID,))
        connectorsEnd = games_curs.fetchall()
        connectorEnd_names = [c['Name'] for c in connectorsEnd]
        connectorStart_names = [c['Name'] for c in connectorsStart]
        startFormatted=""
        for name in connectorStart_names:
            startFormatted += f"{name}\n"
        endFormatted=""
        for name in connectorEnd_names:
            endFormatted += f"{name}\n"
        hintEmbed=discord.Embed(title="Start Hint", description=f"3 random connectors for start and end Pokémon.\n\n{self.startPokeName}:\n{startFormatted}\n{self.endPokeName}:\n{endFormatted}")
        await interaction.response.send_message(embed=hintEmbed, ephemeral=True)
        #await interaction.response.send_message(content=f"Hint:", ephemeral=True)
        games_curs.close()
        games_conn.close()

class FirstPoke(discord.ui.Button):
    def __init__(self, pokemon_id: int, poke_name: str, target_id: int, target_name: str, path_id: int):
        super().__init__(label="Start Poke2Poke Game", style=discord.ButtonStyle.green)
        self.pokemon_id = pokemon_id
        self.poke_name = poke_name
        self.target_id = target_id
        self.target_name = target_name
        self.path_id = path_id
        self.stepCount = 0
        self.label = f"Start with {self.poke_name}"

    async def callback(self, interaction: discord.Interaction):
        # Start the Poke2Poke game with the selected Pokémon IDs
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        gamesDB_curs.execute('''UPDATE P2P_PathTracker SET StartID = ?, TargetID = ? WHERE ID = ?''', (self.pokemon_id, self.target_id, self.path_id))
        gamesDB_conn.commit()
        gamesDB_curs.execute('''SELECT CurrentDexMode FROM P2P_Globals WHERE ID = 1''')
        current_dex_mode = gamesDB_curs.fetchone()
        gamesDB_curs.execute('''SELECT Difficulty FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
        current_difficulty = gamesDB_curs.fetchone()
        currentDifficulty = current_difficulty['Difficulty']
        #get lifelines
        gamesDB_curs.execute('''SELECT LifelinesAvaliable, LifelineUsesLeft FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
        lifelines_available = gamesDB_curs.fetchone()
        lifeline_uses_left = lifelines_available['LifelineUsesLeft']
        lifelines_available = json.loads(lifelines_available['LifelinesAvaliable'])
        #if the list is not empty
        lifelines_list = []
        if lifelines_available:
            for lifeline in lifelines_available:
                gamesDB_curs.execute('''SELECT Name FROM P2P_ConnectorInfo WHERE ID = ?''', (lifeline,))
                lifeline_name = gamesDB_curs.fetchone()
                if lifeline_name:
                    lifelines_list.append(lifeline_name['Name'])
        lifeline_text = ", ".join(lifelines_list) if lifelines_list else "None"
        # if currentDifficulty == 0:
        #     currentDifficulty = 1
        if currentDifficulty > 0:
            difficultyInsert = f"D{currentDifficulty}DexEntries"
            gamesDB_curs.execute(f'''SELECT {difficultyInsert} FROM P2P_DexSettings WHERE Mode = ?''', (current_dex_mode['CurrentDexMode'],))
            max_dex_entries = gamesDB_curs.fetchone()
            maxStepsForDex = max_dex_entries[difficultyInsert]
            gamesDB_curs.execute('''INSERT INTO P2P_DexEntries ("GuildID", "UserID", "PathID", "PCSwitch", "EntityID")
                                    VALUES (?, ?, ?, ?, ?)''', (interaction.guild.id, interaction.user.id, self.path_id, "Pokemon", int(self.pokemon_id)))
            gamesDB_conn.commit()
        gamesDB_curs.close()
        gamesDB_conn.close()
        #view = discord.ui.View()
        #connectionMenu= ConnectionSelect(connection=self.pokemon_id, target_ID=self.target_id, target_name=self.target_name, steps=[f"{self.poke_name}"], stepCount=self.stepCount, path_id=self.path_id)
        #view.add_item(connectionMenu)
        view = ConnectionPicker(connection=self.pokemon_id, target_ID=self.target_id,
                        target_name=self.target_name, steps=[f"{self.poke_name}"],
                        stepCount=self.stepCount, path_id=self.path_id)
        embed = discord.Embed(
            title="Poke2Poke Game",
            description=f"{self.pokemon_id}: {self.poke_name} -> {self.target_id}: {self.target_name}",
            color=discord.Color.green()
        )
        if (lifeline_uses_left is not None and lifeline_uses_left > 0) or currentDifficulty == 0:
            embed.add_field(name="Lifelines", value=lifeline_text, inline=False)
        await interaction.response.edit_message(embed=embed, view=view)

IMAGE_ROOT = os.path.join("p2p_images", "connectors")
IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif")

def slugify(text):
    """Must match slugify() in p2p_make_image_folders.py exactly."""
    text = text.replace("'", "").replace("\u2019", "")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return text or "unnamed"

def find_connector_image(ctype, name):
    """Path of the first image in p2p_images/connectors/<type>/<name-slug>/, or None."""
    folder = os.path.join(IMAGE_ROOT, ctype.lower(), slugify(name))
    if not os.path.isdir(folder):
        return None
    images = sorted(f for f in os.listdir(folder) if f.lower().endswith(IMAGE_EXTS))
    return os.path.join(folder, images[0]) if images else None

class ConnectionPicker(PagedPicker):
    def __init__(self, connection, target_ID, target_name, steps, stepCount, path_id):
        self.target_id = target_ID
        self.target_name = target_name
        self.steps = steps
        self.stepCount = stepCount
        self.path_id = path_id
        self.from_id = connection
        self.stepCount = stepCount
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        options = get_connector_options(gamesDB_curs, connection, self.path_id)
        gamesDB_curs.close()
        gamesDB_conn.close()
        super().__init__(options)

    async def on_go(self, interaction, value, label):#start here open db earlier and use the value to yoink the name without the label
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        gamesDB_curs.execute('''SELECT Name FROM P2P_Connectors WHERE ID = ?''', (int(value),))
        connector_name = gamesDB_curs.fetchone()
        #steps = self.steps + [label]
        steps = self.steps + [connector_name['Name']]
        view = PokemonPicker(connection=int(value), target_ID=self.target_id,
                             target_name=self.target_name, steps=steps,
                             stepCount=self.stepCount, path_id=self.path_id,
                             from_id=self.from_id)
        #check if the connection was a lifeline
        
        gamesDB_curs.execute('''SELECT LifelinesAvaliable, LifelineUsesLeft FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
        lifelines = gamesDB_curs.fetchone()
        lifelineList = json.loads(lifelines['LifelinesAvaliable'] or '[]')
        lifeline_uses_left = lifelines['LifelineUsesLeft']
        lifelines_list = []
        if lifelineList:
            for lifeline in lifelineList:
                gamesDB_curs.execute('''SELECT Name FROM P2P_ConnectorInfo WHERE ID = ?''', (lifeline,))
                lifeline_name = gamesDB_curs.fetchone()
                if lifeline_name:
                    lifelines_list.append(lifeline_name['Name'])
        lifeline_text = ", ".join(lifelines_list) if lifelines_list else "None"
        gamesDB_curs.execute('''SELECT Type, Name FROM P2P_Connectors WHERE ID = ?''', (int(value),))
        connector_type_name = gamesDB_curs.fetchone()
        gamesDB_curs.execute('''SELECT Tier, ID FROM P2P_ConnectorInfo WHERE Name = ?''', (connector_type_name['Type'],))
        connector_info = gamesDB_curs.fetchone()
        if connector_info['ID'] in lifelineList and connector_info['Tier'] > 0:
            gamesDB_curs.execute('''UPDATE P2P_PathTracker SET LifelineUsesLeft = LifelineUsesLeft - 1 WHERE ID = ?''', (self.path_id,))
            gamesDB_conn.commit()
        gamesDB_curs.execute('''SELECT CurrentDexMode FROM P2P_Globals WHERE ID = 1''')
        current_dex_mode = gamesDB_curs.fetchone()
        gamesDB_curs.execute('''SELECT Difficulty FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
        current_difficulty = gamesDB_curs.fetchone()
        currentDifficulty = current_difficulty['Difficulty']
        # if currentDifficulty == 0:
        #     currentDifficulty = 1
        if currentDifficulty > 0:
            difficultyInsert = f"D{currentDifficulty}DexEntries"
            gamesDB_curs.execute(f'''SELECT {difficultyInsert} FROM P2P_DexSettings WHERE Mode = ?''', (current_dex_mode['CurrentDexMode'],))
            max_dex_entries = gamesDB_curs.fetchone()
            maxStepsForDex = max_dex_entries[difficultyInsert]
            if self.stepCount < maxStepsForDex:
                #we can insert into the dex entries table
                gamesDB_curs.execute('''INSERT INTO P2P_DexEntries ("GuildID", "UserID", "PathID", "PCSwitch", "EntityID")
                                        VALUES (?, ?, ?, ?, ?)''', (interaction.guild.id, interaction.user.id, self.path_id, "Connectors", int(value)))
                gamesDB_conn.commit()
        gamesDB_curs.close()
        gamesDB_conn.close()
        embed = discord.Embed(
            title="Poke2Poke Game",
            description=f"Selected connector: {label}\nGoal -> {self.target_name}\nSteps -> {format_steps(steps)}",
            color=discord.Color.green()
        )
        if (lifeline_uses_left is not None and lifeline_uses_left > 0) or currentDifficulty == 0:
            embed.add_field(name="Lifelines", value=lifeline_text, inline=False)
        #await interaction.response.edit_message(embed=embed, view=view)
        image_path = find_connector_image(connector_type_name['Type'], connector_type_name['Name'])
        if image_path:
            ext = os.path.splitext(image_path)[1]
            embed.set_thumbnail(url=f"attachment://connector{ext}")
            attachments = [discord.File(image_path, filename=f"connector{ext}")]
        else:
            attachments = []
        await interaction.response.edit_message(embed=embed, view=view, attachments=attachments)


    async def on_image(self, interaction, value):
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        gamesDB_curs.execute('''SELECT Type, Name FROM P2P_Connectors WHERE ID = ?''', (int(value),))
        connector = gamesDB_curs.fetchone()
        gamesDB_curs.close()
        gamesDB_conn.close()
        path = find_connector_image(connector['Type'], connector['Name']) if connector else None
        if path is None:
            await interaction.response.send_message("No image for this connector yet.", ephemeral=True)
            return
        await interaction.response.send_message(content=f"**{connector['Name']}**", file=discord.File(path), ephemeral=True)

class PokemonPicker(PagedPicker):
    def __init__(self, connection, target_ID, target_name, steps, stepCount, path_id, from_id):
        self.target_id = target_ID
        self.target_name = target_name
        self.steps = steps
        self.stepCount = stepCount
        self.path_id = path_id
        self.from_id = from_id
        self.connector_id = connection
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        connectors = get_pokemon_for_connectors(gamesDB_curs, connection, self.path_id)
        gamesDB_curs.close()
        gamesDB_conn.close()
        CAUGHTEMOJI = "<:caught:1588307767142383668>"
        UNCAUGHTEMOJI = "<:uncaught:1588307809299079299>"
        super().__init__([(p['Name'], str(p['PokeID']), CAUGHTEMOJI if p['owned'] else UNCAUGHTEMOJI) for p in connectors])

    async def on_go(self, interaction, value, label):
        selected_id = int(value)
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        gamesDB_curs.execute('''SELECT * FROM P2P_Pokemon WHERE PokeID = ?''', (selected_id,))
        pokemon = gamesDB_curs.fetchone()
        gamesDB_curs.execute('''INSERT INTO P2P_StepTracker ("GameID", "StepNumber", "FromID", "ConnectorID", "ToID")
                        VALUES (?, ?, ?, ?, ?)''',
                        (self.path_id, self.stepCount + 1, self.from_id, self.connector_id, pokemon['PokeID']))
        gamesDB_conn.commit()
        gamesDB_curs.execute('''SELECT CurrentDexMode FROM P2P_Globals WHERE ID = 1''')
        current_dex_mode = gamesDB_curs.fetchone()
        gamesDB_curs.execute('''SELECT Difficulty FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
        current_difficulty = gamesDB_curs.fetchone()
        currentDifficulty = current_difficulty['Difficulty']
        gamesDB_curs.execute('''SELECT LifelinesAvaliable, LifelineUsesLeft FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
        lifelines_available = gamesDB_curs.fetchone()
        lifeline_uses_left = lifelines_available['LifelineUsesLeft']
        lifelines_available = json.loads(lifelines_available['LifelinesAvaliable'])
        #if the list is not empty
        lifelines_list = []
        if lifelines_available:
            for lifeline in lifelines_available:
                gamesDB_curs.execute('''SELECT Name FROM P2P_ConnectorInfo WHERE ID = ?''', (lifeline,))
                lifeline_name = gamesDB_curs.fetchone()
                if lifeline_name:
                    lifelines_list.append(lifeline_name['Name'])
        lifeline_text = ", ".join(lifelines_list) if lifelines_list else "None"
        # if currentDifficulty == 0:
        #     currentDifficulty = 1
        if currentDifficulty > 0:
            difficultyInsert = f"D{currentDifficulty}DexEntries"
            gamesDB_curs.execute(f'''SELECT {difficultyInsert} FROM P2P_DexSettings WHERE Mode = ?''', (current_dex_mode['CurrentDexMode'],))
            max_dex_entries = gamesDB_curs.fetchone()
            maxStepsForDex = max_dex_entries[difficultyInsert]
            if self.stepCount+1 < maxStepsForDex:
                #we can insert into the dex entries table
                gamesDB_curs.execute('''INSERT INTO P2P_DexEntries ("GuildID", "UserID", "PathID", "PCSwitch", "EntityID")
                                        VALUES (?, ?, ?, ?, ?)''', (interaction.guild.id, interaction.user.id, self.path_id, "Pokemon", int(value)))
                gamesDB_conn.commit()
        gamesDB_curs.close()
        gamesDB_conn.close()
        if pokemon['PokeID'] == self.target_id:
            gamesDB_conn = sqlite3.connect("games.db", timeout=10)
            gamesDB_curs = gamesDB_conn.cursor()
            gamesDB_curs.execute('''UPDATE P2P_PathTracker SET StepCount = ?, FinishedAt = datetime('now', 'localtime') WHERE  ID = ?''', (self.stepCount+1, self.path_id))
            gamesDB_conn.commit()
            gamesDB_curs.execute('''SELECT Difficulty FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
            diffLine = gamesDB_curs.fetchone()
            self.difficulty = diffLine[0]
            gamesDB_curs.execute('''UPDATE P2P_DexEntries SET PathComplete = 1 WHERE PathID = ?''', (self.path_id,))
            gamesDB_conn.commit()
            gamesDB_curs.close()
            gamesDB_conn.close()
            view = discord.ui.View(timeout=None)
            if self.difficulty != 0 or self.difficulty == 0:#fix this. just for testing to use practice for buttons
                view.add_item(ShareScoreButton(label="Share Score", score=self.stepCount+1, Difficulty=self.difficulty))
                view.add_item(ShowShortestPathButton(label="Show Shortest Path", path_id=self.path_id))
            stepsLabel = format_steps(self.steps + [pokemon['Name']])
            embed = discord.Embed(
                title="Poke2Poke Game",
                description=f"Congratulations! You have reached your goal Pokémon: {pokemon['Name']} in {self.stepCount+1} steps\nv- Steps -v \n{stepsLabel}",
                color=discord.Color.green()
            )
            #embed.add_field(name="Lifelines", value=lifeline_text, inline=False)
            #await interaction.response.edit_message(embed=embed, view=view)
            await interaction.response.edit_message(embed=embed, view=view, attachments=[])
            if self.difficulty == 0:
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "PracticeCompletions", type = 0)
            elif self.difficulty == 1:
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "EasyCompletions", type = 0)
            elif self.difficulty == 2:
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "MediumCompletions", type = 0)
            elif self.difficulty == 3:
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "HardCompletions", type = 0)
            if self.difficulty > 0:
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "DailyCompletions", type = 0)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "best_streak", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "perfect_puzzle", type = 2)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "perfect_puzzle", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "games_over_5", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "quick_finish", type = 2)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "short_finish", type = 2)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "lightning_finish", type = 2)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "exact_42_finish", type = 2)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "exact_67_finish", type = 2)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "perfect_long_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "perfect_quick_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "perfect_short_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "perfect_lightning_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "over_5_long_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "over_5_quick_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "over_5_short_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "over_5_lightning_finish", type = 1, args=[self.difficulty])
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "PokemonCount", type = 3)
                await achievementTrigger(guildID=interaction.guild.id, userID=interaction.user.id, eventType = "ConnectorCount", type = 3)
            return
        view = ConnectionPicker(connection=pokemon['PokeID'], target_ID=self.target_id, target_name=self.target_name, steps=self.steps + [pokemon['Name']], stepCount=self.stepCount+1, path_id=self.path_id)
        stepsLabel = format_steps(self.steps + [pokemon['Name']])
        embed = discord.Embed(
            title="Poke2Poke Game",
            description=f"Selected Pokémon: {pokemon['Name']}\nGoal -> {self.target_name}\nSteps -> {stepsLabel}",
            color=discord.Color.green()
        )
        if (lifeline_uses_left is not None and lifeline_uses_left > 0) or currentDifficulty == 0:
            embed.add_field(name="Lifelines", value=lifeline_text, inline=False)
        #embed.add_field(name="Lifelines", value=lifeline_text, inline=False)
        await interaction.response.edit_message(embed=embed, view=view, attachments=[])

class ShareScoreButton(discord.ui.Button):
    def __init__(self, label, score, Difficulty):
        super().__init__(label=label)
        self.score = score
        #if difficulty 1: easy, 2: medium, 3: hard
        self.Difficulty = "easy" if Difficulty == 1 else "medium" if Difficulty == 2 else "hard" if Difficulty == 3 else "practice"

    async def callback(self, interaction: discord.Interaction):
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        gamesDB_curs.execute('''SELECT FlagShameChannel, ShameChannel FROM ServerSettings WHERE GuildID = ?''', (interaction.guild.id,))
        server_settings = gamesDB_curs.fetchone()
        gamesDB_conn.close()
        print(f"{server_settings['FlagShameChannel']} - {server_settings['ShameChannel']}")
        if server_settings['FlagShameChannel'] == 1:
            shame_channel_id = server_settings['ShameChannel']
            #check if its a thread, if so, get thread instead

            shame_channel = interaction.guild.get_channel_or_thread(shame_channel_id)
            if shame_channel:
                #make it an embed
                embed = discord.Embed(
                    title="Poke2Poke Score",
                    description=f"{interaction.user.mention} finished in {self.score} steps on {self.Difficulty} difficulty!",
                    color=discord.Color.blue()
                )
                await shame_channel.send(embed=embed)
                await interaction.response.send_message("Score shared!", ephemeral=True)
        else:
            await interaction.response.send_message("no shame channel set up.", ephemeral=True)

class ShowShortestPathButton(discord.ui.Button):
    def __init__(self, label, path_id):
        super().__init__(label=label)
        self.path_id = path_id

    async def callback(self, interaction: discord.Interaction):
        gamesDB_conn = sqlite3.connect("games.db", timeout=10)
        gamesDB_conn.row_factory = sqlite3.Row
        gamesDB_curs = gamesDB_conn.cursor()
        gamesDB_curs.execute('''SELECT StartID, TargetID FROM P2P_PathTracker WHERE ID = ?''', (self.path_id,))
        boundsIDs = gamesDB_curs.fetchone()
        names = dict((row[0], row[1]) for row in gamesDB_curs.execute('SELECT "PokeID", "Name" FROM P2P_Pokemon'))
        p2c, members = load_graph()
        tiers = load_tiers()
        lifeline_names = {cid: name for name, (cid, tier) in tiers.items() if tier == 1}
        row = make_daily_row(3, tiers, start=boundsIDs['StartID'], target=boundsIDs['TargetID'])
        rules = Rules(row, tiers)
        analysis = analyze(boundsIDs['StartID'], boundsIDs['TargetID'], p2c, members, rules, max_steps=MAX_STEPS)
        gamesDB_conn.close()
        embed = discord.Embed(
            title="Game Info",
            description=describe(analysis, names, rules),
            color=discord.Color.green()
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)
        #await interaction.response.send_message(f"Par Steps: {analysis['shortest_route']}", ephemeral=True)


def format_steps(steps):
    if len(steps) < 3:
        return ' -> '.join(steps)
    lines = [' -> '.join(steps[i:i+3]) for i in range(0, len(steps) - 2, 2)]
    if len(steps) % 2 == 0:  # list ends on a connector with no Pokémon picked yet
        lines.append(' -> '.join(steps[-2:]))
    return '\n'.join(lines)

def get_connector_options(cursor, pokemon_id, pathID):
    cursor.execute('SELECT "ID", "Abbreviation", "SortOrder" FROM P2P_Games')
    games_by_id = {r['ID']: (r['Abbreviation'], r['SortOrder']) for r in cursor.fetchall()}
    cursor.execute('''SELECT LifelinesAvaliable, LifelineUsesLeft, Difficulty FROM P2P_PathTracker WHERE ID = ?''', (pathID,))
    lifelines = cursor.fetchone()
    cursor.execute('''SELECT ID, Name, Tier FROM P2P_ConnectorInfo''')
    connector_info = {r['ID']: (r['Name'], r['Tier']) for r in cursor.fetchall()}
    lifeline_types = {name.lower() for name, tier in connector_info.values() if tier == 1}

    # core connectors (tier 0) are always allowed
    allowed_types = {name.lower() for name, tier in connector_info.values() if tier == 0}

    # lifeline types are allowed only if today's game offers them AND uses remain
    uses_left = lifelines['LifelineUsesLeft']
    if lifelines['Difficulty'] == 0:
        # practice: every lifeline type, always
        allowed_types |= {name.lower() for name, tier in connector_info.values() if tier == 1}
    elif uses_left != 0:                              # -1 = unlimited, so only exactly 0 means none left
        available_ids = json.loads(lifelines['LifelinesAvaliable'] or '[]')
        allowed_types |= {connector_info[i][0].lower() for i in available_ids if i in connector_info}

    placeholders = ",".join("?" * len(allowed_types))
    # cursor.execute(f'''SELECT c.ID, c.Type, c.Name, c.Variant
    #                    FROM P2P_Connectors c
    #                    WHERE lower(c.Type) IN ({placeholders})
    #                      AND EXISTS (SELECT 1 FROM json_each(c.ConnectionList) j
    #                                  WHERE j.value = ?)
    #                    ORDER BY c.ID''', (*allowed_types, pokemon_id))

    # cursor.execute(f'''SELECT c.ID, c.Type, c.Name, c.Variant
    #                FROM P2P_Connectors c
    #                JOIN P2P_ConnectorInfo ci ON lower(ci.Name) = lower(c.Type)
    #                WHERE lower(c.Type) IN ({placeholders})
    #                  AND EXISTS (SELECT 1 FROM json_each(c.ConnectionList) j
    #                              WHERE j.value = ?)
    #                ORDER BY ci.SortOrder, json_extract(c.Variant, '$[0]'), c.Name, c.ID''', (*allowed_types, pokemon_id))

    cursor.execute(f'''SELECT c.ID, c.Type, c.Name, c.Variant,
                    EXISTS (SELECT 1
                        FROM P2P_PathTracker pt
                        JOIN P2P_DexEntries d ON d.GuildID = pt.GuildID AND d.UserID = pt.UserID
                        WHERE pt.ID = ?
                        AND d.PathComplete = 1
                        AND LOWER(d.PCSwitch) = 'connectors'
                        AND d.EntityID = c.ID) AS owned
                   FROM P2P_Connectors c
                   JOIN P2P_ConnectorInfo ci ON lower(ci.Name) = lower(c.Type)
                   WHERE lower(c.Type) IN ({placeholders})
                     AND c.Visibility = 1
                     AND EXISTS (SELECT 1 FROM json_each(c.ConnectionList) j
                                 WHERE j.value = ?)
                   ORDER BY ci.SortOrder,
                            (SELECT MIN(g.SortOrder) FROM json_each(c.Variant) v
                             JOIN P2P_Games g ON g.ID = v.value),
                            c.Name, c.ID''', (pathID, *allowed_types, pokemon_id))

    groups = {}
    for row in cursor.fetchall():
        g = groups.setdefault((row['Type'], row['Name']), {'ids': [], 'games': set(), 'owned': False})
        g['ids'].append(row['ID'])
        g['games'].update(json.loads(row['Variant']))
        g['owned'] = g['owned'] or bool(row['owned'])

    CAUGHTEMOJI = "<:caught:1588307767142383668>"
    UNCAUGHTEMOJI = "<:uncaught:1588307809299079299>"
    options = []
    for (ctype, name), g in groups.items():
        known = [i for i in g['games'] if i in games_by_id]       # skip any ID missing from P2P_Games
        games = [games_by_id[i][0] for i in sorted(known, key=lambda i: games_by_id[i][1])]
        if ctype == "trainer":
            label = f"{ctype} {name}" + (f" ({', '.join(games)})" if games else "")
        elif ctype == "type":
            label = f"{name} {ctype}"
        elif ctype == "evolution family" or ctype == "baby":
            label = f"{ctype}"
        else:
            label = f"{name} {ctype}" + (f" ({', '.join(games)})" if games else "")
        labelEmoji = CAUGHTEMOJI if g['owned'] else UNCAUGHTEMOJI
        #options.append((label[:100], str(g['ids'][0])))
        options.append((label[:100], str(g['ids'][0]), "🛟" if ctype.lower() in lifeline_types else labelEmoji))
    return options


def get_pokemon_for_connectors(cursor, connector_id, pathID):
    cursor.execute('''SELECT DISTINCT p.PokeID, p.Name,
                    EXISTS (SELECT 1
                        FROM P2P_PathTracker pt
                        JOIN P2P_DexEntries d ON d.GuildID = pt.GuildID AND d.UserID = pt.UserID
                        WHERE pt.ID = ?
                        AND d.PathComplete = 1
                        AND LOWER(d.PCSwitch) = 'pokemon'
                        AND d.EntityID = p.PokeID) AS owned
                      FROM P2P_Connectors sel
                      JOIN P2P_Connectors c ON c.Type = sel.Type AND c.Name = sel.Name
                      JOIN json_each(c.ConnectionList) j
                      JOIN P2P_Pokemon p ON p.PokeID = j.value
                      WHERE sel.ID = ?
                      AND c.Visibility = 1
                      ORDER BY p.PokeID''', (int(pathID), int(connector_id)))
    return cursor.fetchall()

class P2PCreateDaily(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client
    @app_commands.command(name="p2p_create_daily", description="Create a daily P2P challenge")
    async def p2p_create_daily(self, interaction: discord.Interaction):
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
                            WHERE ci.Tier = 0''', (a, b))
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
                    if baseClearAnalysis["shortest_steps"] is not None and baseClearAnalysis["shortest_steps"] < 3 and baseClearAnalysis["shortest_steps"] > 1 and analysis["shortest_steps"] > 1 and baseClearAnalysis["routes_by_steps"][2] >= 5 and int(firstOrderConnections[0]) >= 3 and int(firstOrderConnections[1]) >= 3:
                        escape = 1
                elif difficulty == 2:
                    if baseClearAnalysis["shortest_steps"] is not None and baseClearAnalysis["shortest_steps"] < 5 and baseClearAnalysis["shortest_steps"] > 1 and analysis["shortest_steps"] > 1 and int(firstOrderConnections[0]) >= 3 and int(firstOrderConnections[1]) >= 3:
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
        await interaction.response.send_message("Daily P2P challenge created!")

class Poke2PokeDex(commands.Cog):
    def __init__(self, client: commands.Bot):
        self.client = client

    @app_commands.command(name="poke2poke-dex")
    async def p2p_dex(self, interaction: discord.Interaction):
        games_conn=sqlite3.connect("games.db",timeout=10)
        games_conn.row_factory = sqlite3.Row
        games_curs = games_conn.cursor()
        games_curs.execute('''INSERT INTO CommandLog (GuildID, UserID, CommandName) VALUES (?, ?, ?)''', (interaction.guild.id, interaction.user.id, "poke2poke-dex"))
        games_curs.execute('''SELECT * FROM P2P_DexStatsView WHERE GuildID = ? AND UserID = ?''', (interaction.guild.id, interaction.user.id))
        stats = games_curs.fetchone()
        embed = discord.Embed(title="P2P Dex Stats", color=discord.Color.blue())
        embed.add_field(name="Pokedex", value=f"All time:\t\t{stats['PokemonCount']}\npast week:\t\t{stats['PokemonWeek']}\npast 30 days:\t{stats['PokemonMonth']}", inline=False)
        embed.add_field(name="ConnectorDex", value=f"All time:\t\t{stats['ConnectorCount']}\npast week:\t\t{stats['ConnectorsWeek']}\npast 30 days:\t{stats['ConnectorsMonth']}", inline=False)
        games_conn.commit()
        games_conn.close()
        await interaction.response.send_message(embed=embed, ephemeral=True)

HELP_DEFAULT_CATEGORY = "Game Info"          # match your table's spelling; matching ignores capitalization

def build_help_message(category=None):
    """Returns (embed, view) for one help category, with a button for every category."""
    conn = sqlite3.connect("games.db", timeout=10)
    conn.row_factory = sqlite3.Row
    curs = conn.cursor()
    curs.execute('SELECT Category, Content FROM P2P_HelpInfo ORDER BY rowid')   # insertion order
    rows = curs.fetchall()
    curs.close()
    conn.close()
    if not rows:
        return discord.Embed(title="Poke2Poke Help", description="No help available yet."), discord.ui.View()
    pages = {r['Category']: r['Content'] for r in rows}
    if category not in pages:
        category = next((c for c in pages if c.lower() == HELP_DEFAULT_CATEGORY.lower()), rows[0]['Category'])
    embed = discord.Embed(title=f"Poke2Poke Help: {category}", description=pages[category].replace("\\n", "\n")[:4096], color=discord.Color.green())
    view = discord.ui.View(timeout=300)
    for cat in list(pages)[:25]:
        view.add_item(HelpCategoryButton(cat, selected=(cat == category)))
    return embed, view


class HelpButton(discord.ui.Button):
    """The button on the main /poke2poke message."""
    def __init__(self):
        super().__init__(label="Help & Information", style=discord.ButtonStyle.secondary, emoji="❓")

    async def callback(self, interaction: discord.Interaction):
        embed, view = build_help_message()
        await interaction.response.send_message(embed=embed, view=view, ephemeral=True)


class HelpCategoryButton(discord.ui.Button):
    """One per category. The current category's button is highlighted and disabled."""
    def __init__(self, category, selected=False):
        super().__init__(label=category[:80],
                         style=discord.ButtonStyle.primary if selected else discord.ButtonStyle.secondary,
                         disabled=selected)
        self.category = category

    async def callback(self, interaction: discord.Interaction):
        embed, view = build_help_message(self.category)
        await interaction.response.edit_message(embed=embed, view=view)

async def setup(client: commands.Bot):
    await client.add_cog(GradeReport(client))
    await client.add_cog(Leaderboard(client))
    await client.add_cog(FlipGame(client))
    await client.add_cog(GameSettingsGet(client))
    await client.add_cog(GameSettingsSet(client))
    await client.add_cog(GoofsSettingsGet(client))
    await client.add_cog(GoofsSettingsSet(client))
    await client.add_cog(AuctionHouse(client))
    await client.add_cog(RankedLobby(client))
    await client.add_cog(DDTest(client))
    await client.add_cog(Poke2Poke(client))
    await client.add_cog(P2PCreateDaily(client))
    await client.add_cog(Poke2PokeDex(client))