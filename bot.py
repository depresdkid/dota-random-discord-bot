import asyncio
import os
import sys

import discord
from discord import app_commands
from discord.ext import commands

from inventory import render_inventory, render_match, render_party
from randomizer import Build, Pool

TOKEN = os.getenv("DISCORD_TOKEN", "").strip()
GUILD_ID = os.getenv("DISCORD_GUILD_ID", "").strip()
MAX_PLAYERS = 10
TEAM_SIZE = 5

if not TOKEN:
    print("Переменная DISCORD_TOKEN не задана", file=sys.stderr)
    sys.exit(1)

ATTR_COLOR = {
    "str": 0xC23C2A,
    "agi": 0x3E9A3C,
    "int": 0x2E6EC7,
    "all": 0x9B59B6,
}

pool = Pool()


def parse_player_names(raw: str | None) -> list[str]:
    if not raw or not raw.strip():
        return []
    if any(sep in raw for sep in ",;\n"):
        names: list[str] = []
        for line in raw.replace(";", "\n").splitlines():
            for part in line.split(","):
                name = " ".join(part.split())
                if name:
                    names.append(name)
        return names
    return raw.split()


class Bot(commands.Bot):
    async def setup_hook(self) -> None:
        if GUILD_ID:
            guild = discord.Object(id=int(GUILD_ID))
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            print(f"Синхронизировано команд на сервере {GUILD_ID}: {len(synced)}")
        else:
            synced = await self.tree.sync()
            print(f"Синхронизировано глобальных команд: {len(synced)}")


intents = discord.Intents.default()
bot = Bot(command_prefix="!", intents=intents)


@bot.tree.command(name="ping", description="Проверка, что бот онлайн")
async def ping(interaction: discord.Interaction) -> None:
    latency_ms = round(bot.latency * 1000)
    await interaction.response.send_message(f"Pong! {latency_ms} мс")


@bot.tree.command(name="билд", description="Случайный герой и сборка Dota 2")
@app_commands.describe(игроки="Ники через пробел или запятую, до 10 человек")
async def random_build(
    interaction: discord.Interaction,
    игроки: str | None = None,
) -> None:
    names = parse_player_names(игроки)
    if len(names) > MAX_PLAYERS:
        await interaction.response.send_message(
            f"Слишком много игроков: {len(names)}. Максимум {MAX_PLAYERS}.",
            ephemeral=True,
        )
        return

    await interaction.response.defer()

    if not names:
        build = pool.roll()
        embed, file = await asyncio.to_thread(_solo_message, build)
    else:
        players = pool.roll_party(names)
        embed, file = await asyncio.to_thread(_party_message, players)

    await interaction.followup.send(embed=embed, file=file)


@bot.tree.command(name="матч", description="Две команды по 5 героев: герои не повторяются")
@app_commands.describe(
    команда1="Название первой команды",
    команда2="Название второй команды",
)
async def random_match(
    interaction: discord.Interaction,
    команда1: str,
    команда2: str,
) -> None:
    await interaction.response.defer()
    roster_a, roster_b = pool.roll_match(TEAM_SIZE)
    embed, file = await asyncio.to_thread(
        _match_message,
        команда1.strip(),
        roster_a,
        команда2.strip(),
        roster_b,
    )
    await interaction.followup.send(embed=embed, file=file)


def _match_message(
    team_a: str,
    roster_a: list[Build],
    team_b: str,
    roster_b: list[Build],
) -> tuple[discord.Embed, discord.File]:
    def lines(roster: list[Build]) -> str:
        return "\n".join(f"• {build.hero.name}" for build in roster)

    embed = discord.Embed(
        title=f"{team_a}  vs  {team_b}",
        description=f"**{team_a}**\n{lines(roster_a)}\n\n**{team_b}**\n{lines(roster_b)}",
        color=0x2B2D31,
    )
    embed.set_image(url="attachment://match.png")
    embed.set_footer(text="Герои уникальны на весь матч")
    file = discord.File(
        render_match(team_a, roster_a, team_b, roster_b),
        filename="match.png",
    )
    return embed, file


def _party_message(players: list[tuple[str, Build]]) -> tuple[discord.Embed, discord.File]:
    lines = [f"**{name}** — {build.hero.name}" for name, build in players]
    embed = discord.Embed(
        title=f"Пати · {len(players)}",
        description="\n".join(lines),
        color=0x2B2D31,
    )
    embed.set_image(url="attachment://party.png")
    embed.set_footer(text="Случайный билд Dota 2")
    file = discord.File(render_party(players), filename="party.png")
    return embed, file


def _solo_message(build: Build) -> tuple[discord.Embed, discord.File]:
    color = ATTR_COLOR.get(build.hero.attr, 0x2B2D31)
    lines = [
        f"**{index}.** {item.name}"
        for index, item in enumerate(build.slots, start=1)
    ]
    embed = discord.Embed(
        title=build.hero.name,
        description="\n".join(lines),
        color=color,
    )
    embed.set_thumbnail(url=build.hero.image_url)
    embed.set_image(url="attachment://inventory.png")
    embed.set_footer(text="Случайный билд Dota 2")
    file = discord.File(render_inventory(build.slots), filename="inventory.png")
    return embed, file


@bot.event
async def on_ready() -> None:
    print(f"Вошёл как {bot.user} (id={bot.user.id})")
    print(f"Пул: {len(pool.heroes)} героев, {len(pool.boots)} сапог, {len(pool.items)} предметов")


if __name__ == "__main__":
    bot.run(TOKEN)
