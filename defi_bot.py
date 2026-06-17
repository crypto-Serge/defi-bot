"""
DeFi Analytics Telegram Bot
============================
Powered by CoinGecko (overview, protocols, chains, prices, trending)
         + DeFiLlama yields & stablecoins subdomains.
No paid API keys required.
"""

import os
import logging
from datetime import datetime
from typing import Optional

import httpx
from dotenv import load_dotenv
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, BotCommand
from telegram.ext import (
    Application, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, filters,
)
from telegram.constants import ParseMode

load_dotenv()

logging.basicConfig(format="%(asctime)s - %(levelname)s - %(message)s", level=logging.INFO)
logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "YOUR_BOT_TOKEN_HERE")

GECKO        = "https://api.coingecko.com/api/v3"
LLAMA_YIELDS = "https://yields.llama.fi"
LLAMA_STABLES= "https://stablecoins.llama.fi"

# ── Formatting ────────────────────────────────────────────────────────────────

def fmt_usd(v: float) -> str:
    if v >= 1e12: return f"${v/1e12:.2f}T"
    if v >= 1e9:  return f"${v/1e9:.2f}B"
    if v >= 1e6:  return f"${v/1e6:.2f}M"
    if v >= 1e3:  return f"${v/1e3:.2f}K"
    return f"${v:.2f}"

def fmt_pct(v: float) -> str:
    return f"{'🟢' if v >= 0 else '🔴'} {v:+.2f}%"

def ts() -> str:
    return datetime.utcnow().strftime("%H:%M UTC")

# ── HTTP ──────────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept": "application/json",
}

async def get(url: str, params: dict = None) -> Optional[dict | list]:
    try:
        async with httpx.AsyncClient(timeout=25, follow_redirects=True, headers=HEADERS) as c:
            r = await c.get(url, params=params)
            if r.status_code == 200:
                return r.json()
            logger.warning(f"HTTP {r.status_code} for {url}")
    except Exception as e:
        logger.warning(f"HTTP error {url}: {e}")
    return None

# ── Keyboards ─────────────────────────────────────────────────────────────────

def main_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📊 DeFi Overview",   callback_data="overview"),
         InlineKeyboardButton("🏆 Top DeFi Tokens", callback_data="protocols")],
        [InlineKeyboardButton("🔗 Top Blockchains", callback_data="chains"),
         InlineKeyboardButton("💰 Yield Farming",   callback_data="yields")],
        [InlineKeyboardButton("🏦 DeFi Protocols",  callback_data="defi_protocols"),
         InlineKeyboardButton("⛽ ETH & Gas",       callback_data="gas")],
        [InlineKeyboardButton("💹 Quick Prices",    callback_data="prices"),
         InlineKeyboardButton("🔥 Trending",        callback_data="trending")],
        [InlineKeyboardButton("📈 Stablecoins",     callback_data="stables"),
         InlineKeyboardButton("🔍 Search Token",    callback_data="search")],
    ])

def back_kb():
    return InlineKeyboardMarkup([[InlineKeyboardButton("« Main Menu", callback_data="menu")]])

def yields_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🚀 Highest APY",      callback_data="yields_top"),
         InlineKeyboardButton("💵 Stablecoin Pools", callback_data="yields_stable")],
        [InlineKeyboardButton("« Main Menu", callback_data="menu")],
    ])

def prices_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("₿ BTC",   callback_data="qt_bitcoin"),
         InlineKeyboardButton("⟠ ETH",   callback_data="qt_ethereum"),
         InlineKeyboardButton("◎ SOL",   callback_data="qt_solana")],
        [InlineKeyboardButton("BNB",     callback_data="qt_binancecoin"),
         InlineKeyboardButton("AVAX",    callback_data="qt_avalanche-2"),
         InlineKeyboardButton("MATIC",   callback_data="qt_matic-network")],
        [InlineKeyboardButton("LINK",    callback_data="qt_chainlink"),
         InlineKeyboardButton("UNI",     callback_data="qt_uniswap"),
         InlineKeyboardButton("AAVE",    callback_data="qt_aave")],
        [InlineKeyboardButton("CRV",     callback_data="qt_curve-dao-token"),
         InlineKeyboardButton("LDO",     callback_data="qt_lido-dao"),
         InlineKeyboardButton("MKR",     callback_data="qt_maker")],
        [InlineKeyboardButton("🔍 Search any token", callback_data="price_search")],
        [InlineKeyboardButton("« Main Menu", callback_data="menu")],
    ])

def protocols_kb():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("🔵 Aave",     callback_data="dp_aave-v3"),
         InlineKeyboardButton("🟠 Compound", callback_data="dp_compound")],
        [InlineKeyboardButton("🔴 Curve",    callback_data="dp_curve"),
         InlineKeyboardButton("🦄 Uniswap",  callback_data="dp_uniswap-v3")],
        [InlineKeyboardButton("🟡 Lido",     callback_data="dp_lido"),
         InlineKeyboardButton("⚫ MakerDAO", callback_data="dp_makerdao")],
        [InlineKeyboardButton("🟣 Convex",   callback_data="dp_convex-finance"),
         InlineKeyboardButton("⚖️ Balancer", callback_data="dp_balancer")],
        [InlineKeyboardButton("« Main Menu", callback_data="menu")],
    ])

# ── Renderers ─────────────────────────────────────────────────────────────────

async def render_overview() -> str:
    cats   = await get(f"{GECKO}/coins/categories")
    global_data = await get(f"{GECKO}/global")

    lines = ["📊 *DeFi Global Overview*\n"]

    if cats:
        defi = next((c for c in cats if c.get("id") == "decentralized-finance-defi"), None)
        if defi:
            mc  = defi.get("market_cap", 0)
            vol = defi.get("volume_24h", 0)
            chg = defi.get("market_cap_change_24h") or 0
            lines += [
                f"🏦 *DeFi Market Cap:* {fmt_usd(mc)}",
                f"📅 *24h Change:* {fmt_pct(chg)}",
                f"📦 *24h Volume:* {fmt_usd(vol)}\n",
            ]

    if global_data:
        gd      = global_data.get("data", {})
        tot_mc  = gd.get("total_market_cap", {}).get("usd", 0)
        tot_vol = gd.get("total_volume", {}).get("usd", 0)
        mc_pct  = gd.get("market_cap_percentage", {})
        btc_d   = mc_pct.get("btc", 0)
        eth_d   = mc_pct.get("eth", 0)
        n_coins = gd.get("active_cryptocurrencies", 0)
        lines += [
            f"🌐 *Total Crypto MCap:* {fmt_usd(tot_mc)}",
            f"📦 *Total 24h Volume:* {fmt_usd(tot_vol)}",
            f"₿ *BTC Dominance:* {btc_d:.1f}%  |  ⟠ *ETH:* {eth_d:.1f}%",
            f"🪙 *Active Coins:* {n_coins:,}",
        ]

    if len(lines) == 1:
        return "❌ Could not fetch data. Please try again."

    lines.append(f"\n_⏱ {ts()}_")
    return "\n".join(lines)


async def render_protocols(page: int = 0) -> str:
    data = await get(f"{GECKO}/coins/markets", {
        "vs_currency": "usd",
        "category": "decentralized-finance-defi",
        "order": "market_cap_desc",
        "per_page": 10,
        "page": page + 1,
        "sparkline": "false",
        "price_change_percentage": "24h",
    })
    if not data:
        return "❌ Could not fetch DeFi protocols. Please try again."

    start = page * 10
    lines = [f"🏆 *Top DeFi Tokens by Market Cap* (#{start+1}–{start+len(data)})\n"]

    for i, c in enumerate(data, start + 1):
        name  = c.get("name", "?")
        sym   = c.get("symbol", "?").upper()
        mc    = c.get("market_cap") or 0
        price = c.get("current_price") or 0
        chg   = c.get("price_change_percentage_24h") or 0
        rank  = c.get("market_cap_rank", "?")
        lines.append(f"`{i:>2}.` *{name}* (${sym})  #{rank}")
        lines.append(f"     MCap: {fmt_usd(mc)} | ${price:,.4g} {fmt_pct(chg)}")

    lines.append(f"\n_⏱ {ts()}_")
    return "\n".join(lines)


async def render_chains() -> str:
    data = await get(f"{GECKO}/coins/markets", {
        "vs_currency": "usd",
        "category": "layer-1",
        "order": "market_cap_desc",
        "per_page": 10,
        "page": 1,
        "sparkline": "false",
        "price_change_percentage": "24h",
    })
    if not data:
        return "❌ Could not fetch blockchain data. Please try again."

    total_mc = sum(c.get("market_cap") or 0 for c in data)
    max_mc   = data[0].get("market_cap") or 1

    lines = ["🔗 *Top Layer-1 Blockchains*\n_(by market cap)_\n"]

    for i, c in enumerate(data, 1):
        name  = c.get("name", "?")
        sym   = c.get("symbol", "?").upper()
        mc    = c.get("market_cap") or 0
        price = c.get("current_price") or 0
        chg   = c.get("price_change_percentage_24h") or 0
        fill  = int(mc / max_mc * 10)
        bar   = "█" * fill + "░" * (10 - fill)
        lines.append(f"`{i:>2}. {bar}` *{name}* (${sym})")
        lines.append(f"     MCap: {fmt_usd(mc)} | {fmt_pct(chg)}")

    lines.append(f"\n_⏱ {ts()}_")
    return "\n".join(lines)


async def render_yields(mode: str = "top") -> str:
    data = await get(f"{LLAMA_YIELDS}/pools")
    if not data or "data" not in data:
        return "❌ Could not fetch yield data. Please try again."

    pools = data["data"]
    if mode == "stable":
        pools = [p for p in pools if p.get("stablecoin")]
        title = "💵 *Best Stablecoin Yield Pools*"
    else:
        title = "🚀 *Highest APY Pools*"

    pools = [p for p in pools if p.get("tvlUsd", 0) > 1_000_000 and p.get("apy", 0) > 0]
    pools = sorted(pools, key=lambda x: x.get("apy", 0), reverse=True)[:10]

    if not pools:
        return "❌ No pools found."

    lines = [f"{title}\n_(min $1M TVL)_\n"]
    for i, p in enumerate(pools, 1):
        il = "⚠️ IL" if p.get("ilRisk") == "yes" else ""
        lines.append(f"`{i:>2}.` *{p.get('project','?')}* — {p.get('symbol','?')} [{p.get('chain','?')}]")
        lines.append(f"     APY: *{p.get('apy',0):.2f}%* | TVL: {fmt_usd(p.get('tvlUsd',0))} {il}")

    lines += ["\n_⚠️ Not financial advice. DYOR._", f"_⏱ {ts()}_"]
    return "\n".join(lines)


async def render_gas() -> str:
    data = await get(f"{GECKO}/coins/ethereum", {
        "localization": "false", "tickers": "false",
        "community_data": "false", "developer_data": "false",
    })
    if not data:
        return "❌ Could not fetch ETH data. Please try again."

    md   = data.get("market_data", {})
    p    = md.get("current_price", {}).get("usd", 0)
    c24  = md.get("price_change_percentage_24h") or 0
    c7   = md.get("price_change_percentage_7d")  or 0
    mc   = md.get("market_cap", {}).get("usd", 0)
    vol  = md.get("total_volume", {}).get("usd", 0)
    hi   = md.get("high_24h", {}).get("usd", 0)
    lo   = md.get("low_24h", {}).get("usd", 0)
    ath  = md.get("ath", {}).get("usd", 0)
    stk  = md.get("staking_yield", {}).get("value") or 3.5

    lines = [
        "⟠ *Ethereum (ETH)*\n",
        f"💰 *Price:* ${p:,.2f}",
        f"📊 *24h:* {fmt_pct(c24)}  |  *7d:* {fmt_pct(c7)}",
        f"📉 *24h Low:* ${lo:,.2f}  |  *High:* ${hi:,.2f}",
        f"🏦 *Market Cap:* {fmt_usd(mc)}",
        f"📦 *24h Volume:* {fmt_usd(vol)}",
        f"🏔️ *ATH:* ${ath:,.2f}",
        f"\n⛽ *Gas:* use [etherscan.io/gastracker](https://etherscan.io/gastracker) for live fees",
        f"\n_⏱ {ts()}_",
    ]
    return "\n".join(lines)


async def render_trending() -> str:
    data = await get(f"{GECKO}/search/trending")
    if not data:
        return "❌ Could not fetch trending data. Please try again."

    coins = data.get("coins", [])[:10]
    lines = ["🔥 *Trending Tokens*\n_(CoinGecko 24h)_\n"]
    for i, item in enumerate(coins, 1):
        c    = item.get("item", {})
        name = c.get("name", "?")
        sym  = c.get("symbol", "?").upper()
        rank = c.get("market_cap_rank", "?")
        score = c.get("score", i - 1) + 1
        lines.append(f"`{i:>2}.` *{name}* (${sym})")
        lines.append(f"     MCap Rank: #{rank}  |  Score: #{score}")

    lines.append(f"\n_⏱ {ts()}_")
    return "\n".join(lines)


async def render_stablecoins() -> str:
    data = await get(f"{LLAMA_STABLES}/stablecoins?includePrices=true")
    if not data or "peggedAssets" not in data:
        # Fallback to CoinGecko stablecoin category
        return await render_stablecoins_gecko()

    assets = sorted(data["peggedAssets"],
                    key=lambda x: x.get("circulating", {}).get("peggedUSD", 0),
                    reverse=True)[:10]
    total = sum(a.get("circulating", {}).get("peggedUSD", 0) for a in assets)

    lines = ["📈 *Stablecoin Market*\n",
             f"💵 Top 10 total: *{fmt_usd(total)}*\n"]
    for i, a in enumerate(assets, 1):
        mc    = a.get("circulating", {}).get("peggedUSD", 0)
        price = a.get("price") or 1.0
        peg   = "✅" if 0.99 <= price <= 1.01 else f"⚠️ ${price:.4f}"
        lines.append(f"`{i:>2}.` *{a.get('name','?')}* (${a.get('symbol','?')}) {peg}")
        lines.append(f"     MC: {fmt_usd(mc)} | {a.get('pegType','?')}")

    lines.append(f"\n_⏱ {ts()}_")
    return "\n".join(lines)


async def render_stablecoins_gecko() -> str:
    data = await get(f"{GECKO}/coins/markets", {
        "vs_currency": "usd",
        "category": "stablecoins",
        "order": "market_cap_desc",
        "per_page": 10,
        "page": 1,
        "sparkline": "false",
    })
    if not data:
        return "❌ Could not fetch stablecoin data. Please try again."

    total = sum(c.get("market_cap") or 0 for c in data)
    lines = ["📈 *Stablecoin Market*\n", f"💵 Top 10 total: *{fmt_usd(total)}*\n"]

    for i, c in enumerate(data, 1):
        name  = c.get("name", "?")
        sym   = c.get("symbol", "?").upper()
        mc    = c.get("market_cap") or 0
        price = c.get("current_price") or 1.0
        peg   = "✅" if 0.995 <= price <= 1.005 else f"⚠️ ${price:.4f}"
        lines.append(f"`{i:>2}.` *{name}* (${sym}) {peg}")
        lines.append(f"     MC: {fmt_usd(mc)}")

    lines.append(f"\n_⏱ {ts()}_")
    return "\n".join(lines)


async def render_defi_protocols() -> str:
    """Overview of major DeFi protocols with TVL and best APY from yields.llama.fi"""
    pools_data = await get(f"{LLAMA_YIELDS}/pools")

    lines = ["🏦 *Major DeFi Protocols*\n_(TVL & best APY from DeFiLlama)_\n"]

    PROTOCOLS = [
        ("aave-v3",        "🔵 Aave V3"),
        ("aave-v2",        "🔵 Aave V2"),
        ("compound-v3",    "🟠 Compound V3"),
        ("compound",       "🟠 Compound V2"),
        ("curve-dex",      "🔴 Curve"),
        ("uniswap-v3",     "🦄 Uniswap V3"),
        ("lido",           "🟡 Lido"),
        ("makerdao",       "⚫ MakerDAO"),
        ("convex-finance", "🟣 Convex"),
        ("balancer-v2",    "⚖️ Balancer"),
    ]

    if pools_data and "data" in pools_data:
        pools = pools_data["data"]
        # Aggregate by project
        by_proj: dict = {}
        for p in pools:
            proj = p.get("project", "").lower()
            tvl  = p.get("tvlUsd") or 0
            apy  = p.get("apy") or 0
            if proj not in by_proj:
                by_proj[proj] = {"tvl": 0, "best_apy": 0, "n": 0}
            by_proj[proj]["tvl"]      += tvl
            by_proj[proj]["best_apy"]  = max(by_proj[proj]["best_apy"], apy)
            by_proj[proj]["n"]        += 1

        found = 0
        for key, label in PROTOCOLS:
            info = by_proj.get(key)
            if not info:
                # try partial match
                info = next((v for k, v in by_proj.items() if key.split("-")[0] in k), None)
            if info and info["tvl"] > 0:
                tvl  = info["tvl"]
                apy  = info["best_apy"]
                n    = info["n"]
                lines.append(f"{label}")
                lines.append(f"  TVL: *{fmt_usd(tvl)}* | Best APY: *{apy:.2f}%* | Pools: {n}")
                found += 1
            if found >= 8:
                break

        if found == 0:
            lines.append("_Data temporarily unavailable_")
    else:
        lines.append("_Could not fetch pool data. Try again._")

    lines += [
        "\n_💡 Click a protocol name for details:_",
        f"_⏱ {ts()}_"
    ]
    return "\n".join(lines)


async def render_protocol_detail(project_key: str) -> str:
    """Detailed view of one protocol: pools sorted by TVL"""
    data = await get(f"{LLAMA_YIELDS}/pools")
    if not data or "data" not in data:
        return "❌ Could not fetch pool data. Please try again."

    key   = project_key.lower()
    pools = [p for p in data["data"]
             if key in (p.get("project") or "").lower() and (p.get("tvlUsd") or 0) > 0]

    if not pools:
        return f"❌ No pools found for *{project_key}*."

    pools = sorted(pools, key=lambda x: x.get("tvlUsd", 0), reverse=True)[:8]
    total_tvl = sum(p.get("tvlUsd", 0) for p in pools)
    best_apy  = max(p.get("apy", 0) for p in pools)

    name = pools[0].get("project", project_key).title()
    lines = [
        f"🔍 *{name}* — Pool Details\n",
        f"🏦 *Total TVL (shown):* {fmt_usd(total_tvl)}",
        f"🚀 *Best APY:* {best_apy:.2f}%\n",
    ]
    for p in pools:
        sym  = p.get("symbol", "?")
        chain= p.get("chain", "?")
        apy  = p.get("apy") or 0
        tvl  = p.get("tvlUsd") or 0
        il   = " ⚠️IL" if p.get("ilRisk") == "yes" else ""
        lines.append(f"• *{sym}* [{chain}]{il}")
        lines.append(f"  APY: *{apy:.2f}%* | TVL: {fmt_usd(tvl)}")

    lines += ["\n_⚠️ Not financial advice. DYOR._", f"_⏱ {ts()}_"]
    return "\n".join(lines)


async def render_quick_price(coin_id: str) -> str:
    """Fast price lookup by CoinGecko ID"""
    data = await get(f"{GECKO}/simple/price", {
        "ids": coin_id,
        "vs_currencies": "usd",
        "include_24hr_change": "true",
        "include_market_cap": "true",
        "include_24hr_vol": "true",
    })
    if not data or coin_id not in data:
        return await render_price(coin_id)  # fallback to full lookup

    d    = data[coin_id]
    p    = d.get("usd", 0)
    chg  = d.get("usd_24h_change") or 0
    mc   = d.get("usd_market_cap") or 0
    vol  = d.get("usd_24h_vol") or 0
    name = coin_id.replace("-", " ").title()

    return "\n".join([
        f"💹 *{name}*\n",
        f"💰 *Price:* ${p:,.6g}",
        f"📊 *24h:* {fmt_pct(chg)}",
        f"🏦 *Market Cap:* {fmt_usd(mc)}",
        f"📦 *24h Volume:* {fmt_usd(vol)}",
        f"\n_⏱ {ts()}_",
    ])


async def render_price(query: str) -> str:
    search = await get(f"{GECKO}/search", {"query": query})
    if not search or not search.get("coins"):
        return f"❌ Token *{query}* not found."

    coin = search["coins"][0]
    cid  = coin["id"]
    name = coin["name"]
    sym  = coin["symbol"].upper()

    data = await get(f"{GECKO}/coins/{cid}", {
        "localization": "false", "tickers": "false",
        "community_data": "false", "developer_data": "false",
    })
    if not data:
        return f"❌ Could not load data for *{name}*."

    md   = data.get("market_data", {})
    p    = md.get("current_price", {}).get("usd", 0)
    c24  = md.get("price_change_percentage_24h") or 0
    c7   = md.get("price_change_percentage_7d")  or 0
    c30  = md.get("price_change_percentage_30d") or 0
    mc   = md.get("market_cap", {}).get("usd", 0)
    vol  = md.get("total_volume", {}).get("usd", 0)
    hi   = md.get("high_24h", {}).get("usd", 0)
    lo   = md.get("low_24h", {}).get("usd", 0)
    ath  = md.get("ath", {}).get("usd", 0)
    rank = data.get("market_cap_rank", "?")

    return "\n".join([
        f"💹 *{name}* (${sym})\n",
        f"💰 *Price:* ${p:,.6g}",
        f"📊 *24h:* {fmt_pct(c24)}  |  *7d:* {fmt_pct(c7)}  |  *30d:* {fmt_pct(c30)}",
        f"📉 *Low:* ${lo:,.6g}  |  *High:* ${hi:,.6g}",
        f"🏦 *Market Cap:* {fmt_usd(mc)} (Rank #{rank})",
        f"📦 *24h Volume:* {fmt_usd(vol)}",
        f"🏔️ *ATH:* ${ath:,.6g}",
        f"\n_⏱ {ts()}_",
    ])


async def render_protocol(query: str) -> str:
    search = await get(f"{GECKO}/search", {"query": query})
    if not search or not search.get("coins"):
        return f"❌ *{query}* not found.\n\nTry: uniswap, aave, curve, maker, lido, chainlink..."

    coin = search["coins"][0]
    cid  = coin["id"]

    data = await get(f"{GECKO}/coins/{cid}", {
        "localization": "false", "tickers": "false",
        "community_data": "false", "developer_data": "false",
    })
    if not data:
        return f"❌ Could not load protocol data."

    name  = data.get("name", "?")
    sym   = data.get("symbol", "?").upper()
    rank  = data.get("market_cap_rank", "?")
    cats  = ", ".join(data.get("categories", [])[:3])
    desc  = data.get("description", {}).get("en", "")
    hp    = data.get("links", {}).get("homepage", [""])[0]
    md    = data.get("market_data", {})
    p     = md.get("current_price", {}).get("usd", 0)
    mc    = md.get("market_cap", {}).get("usd", 0)
    c24   = md.get("price_change_percentage_24h") or 0
    c7    = md.get("price_change_percentage_7d")  or 0

    lines = [f"🔍 *{name}* (${sym})\n",
             f"📂 *Category:* {cats}",
             f"💰 *Price:* ${p:,.6g}",
             f"🏦 *Market Cap:* {fmt_usd(mc)} (Rank #{rank})",
             f"📊 *24h:* {fmt_pct(c24)}  |  *7d:* {fmt_pct(c7)}"]
    if desc:
        clean = desc.replace("\r\n", " ").replace("\n", " ")
        lines.append(f"\n_{clean[:250]}{'...' if len(clean) > 250 else ''}_")
    if hp:
        lines.append(f"\n🌐 [Website]({hp})")
    lines.append(f"\n_⏱ {ts()}_")
    return "\n".join(lines)

# ── Command handlers ───────────────────────────────────────────────────────────

async def cmd_start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        f"👋 *Welcome, {update.effective_user.first_name}!*\n\n"
        "I'm your *DeFi Analytics Bot* — real-time data powered by CoinGecko & DeFiLlama.\n\n"
        "Choose a category below 👇",
        parse_mode=ParseMode.MARKDOWN, reply_markup=main_kb()
    )

async def cmd_help(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text(
        "📖 *Commands*\n\n"
        "/overview — DeFi market overview\n"
        "/protocols — Top DeFi tokens\n"
        "/chains — Top blockchains\n"
        "/yields — Best yield pools\n"
        "/gas — ETH price & info\n"
        "/trending — Trending tokens\n"
        "/stables — Stablecoin market\n"
        "/price `<token>` — e.g. `/price ETH`\n"
        "/protocol `<name>` — e.g. `/protocol aave`",
        parse_mode=ParseMode.MARKDOWN, reply_markup=back_kb()
    )

def _make_cmd(render_fn, loading="⏳ *Fetching data...*", kb_fn=None):
    async def handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
        msg  = await update.message.reply_text(loading, parse_mode=ParseMode.MARKDOWN)
        text = await render_fn()
        await msg.edit_text(text, parse_mode=ParseMode.MARKDOWN,
                            reply_markup=(kb_fn() if kb_fn else back_kb()),
                            disable_web_page_preview=True)
    return handler

cmd_overview       = _make_cmd(render_overview)
cmd_chains         = _make_cmd(render_chains)
cmd_gas            = _make_cmd(render_gas)
cmd_trending       = _make_cmd(render_trending)
cmd_stables        = _make_cmd(render_stablecoins)
cmd_protocols      = _make_cmd(render_protocols)
cmd_yields         = _make_cmd(render_yields, kb_fn=yields_kb)
cmd_defi_protocols = _make_cmd(render_defi_protocols, kb_fn=protocols_kb)

async def cmd_price(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        return await update.message.reply_text("Usage: `/price ETH`", parse_mode=ParseMode.MARKDOWN)
    q   = " ".join(ctx.args)
    msg = await update.message.reply_text(f"⏳ *Looking up {q}...*", parse_mode=ParseMode.MARKDOWN)
    await msg.edit_text(await render_price(q), parse_mode=ParseMode.MARKDOWN, reply_markup=back_kb())

async def cmd_protocol(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    if not ctx.args:
        return await update.message.reply_text("Usage: `/protocol aave`", parse_mode=ParseMode.MARKDOWN)
    q   = " ".join(ctx.args)
    msg = await update.message.reply_text(f"⏳ *Searching {q}...*", parse_mode=ParseMode.MARKDOWN)
    await msg.edit_text(await render_protocol(q), parse_mode=ParseMode.MARKDOWN,
                        reply_markup=back_kb(), disable_web_page_preview=True)

# ── Button callback ────────────────────────────────────────────────────────────

async def button(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    q    = update.callback_query
    data = q.data
    await q.answer()

    if data == "menu":
        await q.edit_message_text("🏠 *DeFi Analytics Bot*\n\nChoose a category 👇",
                                  parse_mode=ParseMode.MARKDOWN, reply_markup=main_kb())
        return

    await q.edit_message_text("⏳ *Fetching live data...*", parse_mode=ParseMode.MARKDOWN)
    text, kb = "", back_kb()

    if   data == "overview":     text = await render_overview()
    elif data == "protocols":
        text = await render_protocols(0)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("Next 10 »", callback_data="proto_p1")],
            [InlineKeyboardButton("« Main Menu", callback_data="menu")],
        ])
    elif data == "proto_p1":
        text = await render_protocols(1)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("« Top 10", callback_data="protocols"),
             InlineKeyboardButton("Next »",   callback_data="proto_p2")],
            [InlineKeyboardButton("« Main Menu", callback_data="menu")],
        ])
    elif data == "proto_p2":
        text = await render_protocols(2)
        kb = InlineKeyboardMarkup([
            [InlineKeyboardButton("« Prev", callback_data="proto_p1")],
            [InlineKeyboardButton("« Main Menu", callback_data="menu")],
        ])
    elif data == "chains":                text = await render_chains()
    elif data in ("yields","yields_top"): text, kb = await render_yields("top"),    yields_kb()
    elif data == "yields_stable":         text, kb = await render_yields("stable"),  yields_kb()
    elif data == "gas":                   text = await render_gas()
    elif data == "trending":              text = await render_trending()
    elif data == "stables":               text = await render_stablecoins()

    # ── NEW: DeFi Protocols ──
    elif data == "defi_protocols":
        text, kb = await render_defi_protocols(), protocols_kb()
    elif data.startswith("dp_"):
        proj = data[3:]
        text = await render_protocol_detail(proj)
        kb   = protocols_kb()

    # ── NEW: Quick Prices keyboard ──
    elif data == "prices":
        text = "💹 *Quick Prices*\n\nSelect a token or search any:"
        kb   = prices_kb()
    elif data.startswith("qt_"):
        coin_id = data[3:]
        text    = await render_quick_price(coin_id)
        kb      = prices_kb()
    elif data == "price_search":
        text = "🔍 Type any token name or ticker\n\nExamples: `PEPE`, `arbitrum`, `injective`"
        ctx.user_data["await"] = "price"

    elif data == "search":
        text = "🔍 *Protocol / Token Search*\n\nType a name:\n`uniswap`, `aave`, `curve`, `chainlink`"
        ctx.user_data["await"] = "protocol"
    else:
        text = "⚠️ Unknown action."

    await q.edit_message_text(text, parse_mode=ParseMode.MARKDOWN,
                              reply_markup=kb, disable_web_page_preview=True)

# ── Free-text handler ──────────────────────────────────────────────────────────

async def text_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    txt     = update.message.text.strip()
    waiting = ctx.user_data.get("await")

    if waiting == "price":
        ctx.user_data["await"] = None
        msg = await update.message.reply_text(f"⏳ *Looking up {txt}...*", parse_mode=ParseMode.MARKDOWN)
        await msg.edit_text(await render_price(txt), parse_mode=ParseMode.MARKDOWN, reply_markup=back_kb())

    elif waiting == "protocol":
        ctx.user_data["await"] = None
        msg = await update.message.reply_text(f"⏳ *Searching {txt}...*", parse_mode=ParseMode.MARKDOWN)
        await msg.edit_text(await render_protocol(txt), parse_mode=ParseMode.MARKDOWN,
                            reply_markup=back_kb(), disable_web_page_preview=True)

    elif len(txt) <= 10 and txt.replace("-", "").isalpha():
        msg = await update.message.reply_text(f"⏳ *Looking up {txt.upper()}...*", parse_mode=ParseMode.MARKDOWN)
        await msg.edit_text(await render_price(txt), parse_mode=ParseMode.MARKDOWN, reply_markup=back_kb())

    else:
        await update.message.reply_text(
            "👋 Use the menu or type a ticker like `ETH`, `BTC`, `AAVE`",
            parse_mode=ParseMode.MARKDOWN, reply_markup=main_kb()
        )

# ── Main ───────────────────────────────────────────────────────────────────────

async def post_init(app: Application):
    await app.bot.set_my_commands([
        BotCommand("start",    "Main menu"),
        BotCommand("overview", "DeFi market overview"),
        BotCommand("protocols","Top DeFi tokens"),
        BotCommand("chains",   "Top blockchains"),
        BotCommand("yields",   "Best yield pools"),
        BotCommand("gas",      "ETH price & info"),
        BotCommand("trending", "Trending tokens"),
        BotCommand("stables",  "Stablecoin market"),
        BotCommand("price",    "Token price — /price ETH"),
        BotCommand("protocol", "Token info — /protocol aave"),
        BotCommand("help",     "All commands"),
    ])

def main():
    if BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
        print("❌ Set TELEGRAM_BOT_TOKEN in your .env file first!")
        return

    app = Application.builder().token(BOT_TOKEN).post_init(post_init).build()

    app.add_handler(CommandHandler("start",    cmd_start))
    app.add_handler(CommandHandler("help",     cmd_help))
    app.add_handler(CommandHandler("overview", cmd_overview))
    app.add_handler(CommandHandler("protocols",cmd_protocols))
    app.add_handler(CommandHandler("defi",     cmd_defi_protocols))
    app.add_handler(CommandHandler("chains",   cmd_chains))
    app.add_handler(CommandHandler("yields",   cmd_yields))
    app.add_handler(CommandHandler("gas",      cmd_gas))
    app.add_handler(CommandHandler("trending", cmd_trending))
    app.add_handler(CommandHandler("stables",  cmd_stables))
    app.add_handler(CommandHandler("price",    cmd_price))
    app.add_handler(CommandHandler("protocol", cmd_protocol))
    app.add_handler(CallbackQueryHandler(button))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, text_handler))

    print("🚀 DeFi Analytics Bot is running! Press Ctrl+C to stop.")
    app.run_polling(allowed_updates=Update.ALL_TYPES)

if __name__ == "__main__":
    main()
