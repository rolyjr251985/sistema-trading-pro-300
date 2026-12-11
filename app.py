import streamlit as st
import yfinance as yf
import pandas as pd
import numpy as np
import plotly.graph_objects as go
from plotly.subplots import make_subplots
import requests

# =========================================================================
# CONFIGURACIÓN DE PÁGINA Y ESTILOS VISUALES
# =========================================================================
st.set_page_config(
    page_title="Sistema de Inteligencia Financiera Pro",
    page_icon="📈",
    layout="wide",
    initial_sidebar_state="expanded"
)

st.markdown("""
<style>
    .main { background-color: #0e1117; }
    .stButton>button {
        width: 100%;
        border-radius: 6px;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

# =========================================================================
# UNIVERSO DE ACTIVOS: TOP 10 CRIPTO + TOP 500 ACTIVOS DE BOLSA EE. UU.
# =========================================================================
TOP_10_CRIPTOS = {
    "BTC-USD": "Bitcoin",
    "ETH-USD": "Ethereum",
    "USDT-USD": "Tether",
    "BNB-USD": "BNB",
    "SOL-USD": "Solana",
    "USDC-USD": "USD Coin",
    "XRP-USD": "XRP",
    "TON-USD": "Toncoin",
    "DOGE-USD": "Dogecoin",
    "ADA-USD": "Cardano",
}

BOLSA_EEUU_500 = {
    # ETFs Principales, Índices y Materias Primas Clave
    "SPY": "SPDR S&P 500 ETF Trust",
    "QQQ": "Invesco QQQ Trust",
    "IWM": "iShares Russell 2000 ETF",
    "DIA": "SPDR Dow Jones Industrial Average ETF",
    "GLD": "SPDR Gold Shares",
    "SLV": "iShares Silver Trust",
    "TLT": "iShares 20+ Year Treasury Bond ETF",
    "IEF": "iShares 7-10 Year Treasury Bond ETF",
    "HYG": "iShares iBoxx High Yield Corporate Bond ETF",
    "LQD": "iShares iBoxx Investment Grade Corporate Bond ETF",
    "EEM": "iShares MSCI Emerging Markets ETF",
    "EFA": "iShares MSCI EAFE ETF",
    "XLF": "Financial Select Sector SPDR Fund",
    "XLK": "Technology Select Sector SPDR Fund",
    "XLE": "Energy Select Sector SPDR Fund",
    "XLV": "Health Care Select Sector SPDR Fund",
    "XLI": "Industrial Select Sector SPDR Fund",
    "XLY": "Consumer Discretionary Select Sector SPDR Fund",
    "XLP": "Consumer Staples Select Sector SPDR Fund",
    "XLU": "Utilities Select Sector SPDR Fund",
    "XLB": "Materials Select Sector SPDR Fund",
    "XLRE": "Real Estate Select Sector SPDR Fund",
    "XLC": "Communication Services Select Sector SPDR Fund",
    "SMH": "VanEck Semiconductor ETF",
    "SOXX": "iShares Semiconductor ETF",
    "XBI": "SPDR S&P Biotech ETF",
    "KRE": "SPDR S&P Regional Banking ETF",
    "GDX": "VanEck Gold Miners ETF",
    "GDXJ": "VanEck Junior Gold Miners ETF",
    "USO": "United States Oil Fund",
    "UNG": "United States Natural Gas Fund",
    "ARKK": "ARK Innovation ETF",
    "IBIT": "iShares Bitcoin Trust ETF",
    "^GSPC": "S&P 500 Index",
    "^IXIC": "NASDAQ Composite",
    "^DJI": "Dow Jones Industrial Average",
    "^RUT": "Russell 2000 Index",
    "^NDX": "Nasdaq-100 Index",
    "^VIX": "CBOE Volatility Index",
    "GC=F": "Gold Futures",
    "SI=F": "Silver Futures",
    "CL=F": "Crude Oil WTI Futures",
    "BZ=F": "Brent Crude Oil Futures",
    "NG=F": "Natural Gas Futures",
    "HG=F": "Copper Futures",
    "PL=F": "Platinum Futures",
    "PA=F": "Palladium Futures",

    # Mega Caps y Tecnología (NYSE / NASDAQ)
    "AAPL": "Apple Inc.",
    "MSFT": "Microsoft Corporation",
    "NVDA": "NVIDIA Corporation",
    "GOOGL": "Alphabet Inc. (Class A)",
    "GOOG": "Alphabet Inc. (Class C)",
    "AMZN": "Amazon.com Inc.",
    "META": "Meta Platforms Inc.",
    "TSLA": "Tesla Inc.",
    "BRK-B": "Berkshire Hathaway Inc. (Class B)",
    "BRK-A": "Berkshire Hathaway Inc. (Class A)",
    "AVGO": "Broadcom Inc.",
    "TSM": "Taiwan Semiconductor Manufacturing",
    "ORCL": "Oracle Corporation",
    "NFLX": "Netflix Inc.",
    "CRM": "Salesforce Inc.",
    "ADBE": "Adobe Inc.",
    "AMD": "Advanced Micro Devices Inc.",
    "INTC": "Intel Corporation",
    "QCOM": "Qualcomm Incorporated",
    "TXN": "Texas Instruments Incorporated",
    "AMAT": "Applied Materials Inc.",
    "MU": "Micron Technology Inc.",
    "LRCX": "Lam Research Corporation",
    "KLAC": "KLA Corporation",
    "ASML": "ASML Holding N.V.",
    "ARM": "Arm Holdings plc",
    "MRVL": "Marvell Technology Inc.",
    "SNPS": "Synopsys Inc.",
    "CDNS": "Cadence Design Systems Inc.",
    "PLTR": "Palantir Technologies Inc.",
    "NOW": "ServiceNow Inc.",
    "INTU": "Intuit Inc.",
    "PANW": "Palo Alto Networks Inc.",
    "CRWD": "CrowdStrike Holdings Inc.",
    "FTNT": "Fortinet Inc.",
    "SNOW": "Snowflake Inc.",
    "DDOG": "Datadog Inc.",
    "NET": "Cloudflare Inc.",
    "SHOP": "Shopify Inc.",
    "COIN": "Coinbase Global Inc.",
    "MSTR": "MicroStrategy Incorporated",
    "HOOD": "Robinhood Markets Inc.",
    "UBER": "Uber Technologies Inc.",
    "ABNB": "Airbnb Inc.",
    "BKNG": "Booking Holdings Inc.",
    "SPOT": "Spotify Technology S.A.",
    "CSCO": "Cisco Systems Inc.",
    "IBM": "International Business Machines",
    "ACN": "Accenture plc",
    "ADP": "Automatic Data Processing Inc.",
    "FI": "Fiserv Inc.",
    "FIS": "Fidelity National Information Services",
    "PYPL": "PayPal Holdings Inc.",
    "SQ": "Block Inc.",
    "MELI": "MercadoLibre Inc.",
    "SE": "Sea Limited",
    "BIDU": "Baidu Inc.",
    "PDD": "PDD Holdings Inc.",
    "BABA": "Alibaba Group Holding Ltd.",
    "JD": "JD.com Inc.",

    # Finanzas, Banca y Seguros
    "JPM": "JPMorgan Chase & Co.",
    "BAC": "Bank of America Corporation",
    "WFC": "Wells Fargo & Company",
    "C": "Citigroup Inc.",
    "GS": "Goldman Sachs Group Inc.",
    "MS": "Morgan Stanley",
    "BLK": "BlackRock Inc.",
    "SCHW": "Charles Schwab Corporation",
    "AXP": "American Express Company",
    "V": "Visa Inc.",
    "MA": "Mastercard Incorporated",
    "COF": "Capital One Financial Corp.",
    "USB": "U.S. Bancorp",
    "PNC": "PNC Financial Services Group",
    "TFC": "Truist Financial Corporation",
    "BK": "Bank of New York Mellon Corp.",
    "STT": "State Street Corporation",
    "SPGI": "S&P Global Inc.",
    "CME": "CME Group Inc.",
    "ICE": "Intercontinental Exchange Inc.",
    "MCO": "Moody's Corporation",
    "MSCI": "MSCI Inc.",
    "NDAQ": "Nasdaq Inc.",
    "BX": "Blackstone Inc.",
    "KKR": "KKR & Co. Inc.",
    "APO": "Apollo Global Management Inc.",
    "ARES": "Ares Management Corporation",
    "CB": "Chubb Limited",
    "PGR": "Progressive Corporation",
    "MMC": "Marsh & McLennan Companies",
    "AON": "Aon plc",
    "AJG": "Arthur J. Gallagher & Co.",
    "MET": "MetLife Inc.",
    "PRU": "Prudential Financial Inc.",
    "ALL": "Allstate Corporation",
    "TRV": "Travelers Companies Inc.",
    "AIG": "American International Group",

    # Salud y Farmacéuticas
    "LLY": "Eli Lilly and Company",
    "UNH": "UnitedHealth Group Incorporated",
    "JNJ": "Johnson & Johnson",
    "ABBV": "AbbVie Inc.",
    "MRK": "Merck & Co. Inc.",
    "PFE": "Pfizer Inc.",
    "TMO": "Thermo Fisher Scientific Inc.",
    "ABT": "Abbott Laboratories",
    "DHR": "Danaher Corporation",
    "AMGN": "Amgen Inc.",
    "GILD": "Gilead Sciences Inc.",
    "VRTX": "Vertex Pharmaceuticals Inc.",
    "REGN": "Regeneron Pharmaceuticals Inc.",
    "ISRG": "Intuitive Surgical Inc.",
    "SYK": "Stryker Corporation",
    "BSX": "Boston Scientific Corporation",
    "MDT": "Medtronic plc",
    "ELV": "Elevance Health Inc.",
    "CI": "The Cigna Group",
    "CVS": "CVS Health Corporation",
    "HUM": "Humana Inc.",
    "HCA": "HCA Healthcare Inc.",
    "MCK": "McKesson Corporation",
    "COR": "Cencora Inc.",
    "CAH": "Cardinal Health Inc.",
    "ZTS": "Zoetis Inc.",
    "BDX": "Becton, Dickinson and Company",
    "EW": "Edwards Lifesciences Corp.",
    "IDXX": "IDEXX Laboratories Inc.",
    "IQV": "IQVIA Holdings Inc.",
    "A": "Agilent Technologies Inc.",
    "MTD": "Mettler-Toledo International",
    "WAT": "Waters Corporation",
    "RMD": "ResMed Inc.",
    "ALGN": "Align Technology Inc.",
    "DXCM": "DexCom Inc.",
    "MRNA": "Moderna Inc.",
    "NVO": "Novo Nordisk A/S",
    "AZN": "AstraZeneca PLC",
    "NVS": "Novartis AG",
    "SNY": "Sanofi",
    "GSK": "GSK plc",
    "TAK": "Takeda Pharmaceutical",

    # Consumo Masivo y Discrecional
    "WMT": "Walmart Inc.",
    "COST": "Costco Wholesale Corporation",
    "HD": "Home Depot Inc.",
    "LOW": "Lowe's Companies Inc.",
    "TGT": "Target Corporation",
    "PG": "Procter & Gamble Company",
    "KO": "Coca-Cola Company",
    "PEP": "PepsiCo Inc.",
    "MCD": "McDonald's Corporation",
    "SBUX": "Starbucks Corporation",
    "NKE": "NIKE Inc.",
    "TJX": "TJX Companies Inc.",
    "ROST": "Ross Stores Inc.",
    "LULU": "Lululemon Athletica Inc.",
    "ORLY": "O'Reilly Automotive Inc.",
    "AZO": "AutoZone Inc.",
    "CMG": "Chipotle Mexican Grill Inc.",
    "MAR": "Marriott International Inc.",
    "HLT": "Hilton Worldwide Holdings Inc.",
    "DIS": "Walt Disney Company",
    "CMCSA": "Comcast Corporation",
    "PM": "Philip Morris International Inc.",
    "MO": "Altria Group Inc.",
    "MDLZ": "Mondelez International Inc.",
    "KHC": "Kraft Heinz Company",
    "GIS": "General Mills Inc.",
    "K": "Kellanova",
    "CL": "Colgate-Palmolive Company",
    "KMB": "Kimberly-Clark Corporation",
    "EL": "Estée Lauder Companies Inc.",
    "F": "Ford Motor Company",
    "GM": "General Motors Company",
    "TM": "Toyota Motor Corporation",
    "HMC": "Honda Motor Co. Ltd.",
    "RIVN": "Rivian Automotive Inc.",
    "LCID": "Lucid Group Inc.",
    "DLTR": "Dollar Tree Inc.",
    "DG": "Dollar General Corporation",
    "BBY": "Best Buy Co. Inc.",
    "EBAY": "eBay Inc.",
    "ETSY": "Etsy Inc.",

    # Energía, Industria, Materiales y Servicios Públicos
    "XOM": "Exxon Mobil Corporation",
    "CVX": "Chevron Corporation",
    "COP": "ConocoPhillips",
    "SLB": "SLB",
    "EOG": "EOG Resources Inc.",
    "MPC": "Marathon Petroleum Corporation",
    "PSX": "Phillips 66",
    "VLO": "Valero Energy Corporation",
    "OXY": "Occidental Petroleum Corporation",
    "HAL": "Halliburton Company",
    "BKR": "Baker Hughes Company",
    "KMI": "Kinder Morgan Inc.",
    "WMB": "Williams Companies Inc.",
    "OKE": "ONEOK Inc.",
    "TRGP": "Targa Resources Corp.",
    "EQT": "EQT Corporation",
    "DVN": "Devon Energy Corporation",
    "FANG": "Diamondback Energy Inc.",
    "GE": "GE Aerospace",
    "GEV": "GE Vernova Inc.",
    "CAT": "Caterpillar Inc.",
    "DE": "Deere & Company",
    "BA": "Boeing Company",
    "LMT": "Lockheed Martin Corporation",
    "RTX": "RTX Corporation",
    "NOC": "Northrop Grumman Corporation",
    "GD": "General Dynamics Corporation",
    "HON": "Honeywell International Inc.",
    "UNP": "Union Pacific Corporation",
    "CSX": "CSX Corporation",
    "NSC": "Norfolk Southern Corporation",
    "UPS": "United Parcel Service Inc.",
    "FDX": "FedEx Corporation",
    "MMM": "3M Company",
    "ETN": "Eaton Corporation plc",
    "EMR": "Emerson Electric Co.",
    "ITW": "Illinois Tool Works Inc.",
    "PH": "Parker-Hannifin Corporation",
    "ROK": "Rockwell Automation Inc.",
    "WM": "Waste Management Inc.",
    "RSG": "Republic Services Inc.",
    "LIN": "Linde plc",
    "APD": "Air Products and Chemicals Inc.",
    "ECL": "Ecolab Inc.",
    "SHW": "Sherwin-Williams Company",
    "FCX": "Freeport-McMoRan Inc.",
    "NEM": "Newmont Corporation",
    "SCCO": "Southern Copper Corporation",
    "NUE": "Nucor Corporation",
    "STLD": "Steel Dynamics Inc.",
    "VMC": "Vulcan Materials Company",
    "MLM": "Martin Marietta Materials Inc.",
    "DOW": "Dow Inc.",
    "DD": "DuPont de Nemours Inc.",
    "CTVA": "Corteva Inc.",
    "CF": "CF Industries Holdings Inc.",
    "MOS": "Mosaic Company",
    "NEE": "NextEra Energy Inc.",
    "SO": "Southern Company",
    "DUK": "Duke Energy Corporation",
    "AEP": "American Electric Power Co.",
    "SRE": "Sempra",
    "D": "Dominion Energy Inc.",
    "PCG": "PG&E Corporation",
    "EXC": "Exelon Corporation",
    "XEL": "Xcel Energy Inc.",
    "ED": "Consolidated Edison Inc.",
    "WEC": "WEC Energy Group Inc.",
    "ES": "Eversource Energy",
    "PEG": "Public Service Enterprise Group",
    "AWK": "American Water Works Co.",
    "AMT": "American Tower Corporation",
    "PLD": "Prologis Inc.",
    "EQIX": "Equinix Inc.",
    "CCI": "Crown Castle Inc.",
    "PSA": "Public Storage",
    "O": "Realty Income Corporation",
    "WELL": "Welltower Inc.",
    "SPG": "Simon Property Group Inc.",
    "VICI": "VICI Properties Inc.",
    "DLR": "Digital Realty Trust Inc.",
    "T": "AT&T Inc.",
    "VZ": "Verizon Communications Inc.",
    "TMUS": "T-Mobile US Inc.",
    "CHTR": "Charter Communications Inc.",
    "WBD": "Warner Bros. Discovery Inc.",
    "FOXA": "Fox Corporation",
    "NWSA": "News Corporation",
    "DAL": "Delta Air Lines Inc.",
    "UAL": "United Airlines Holdings Inc.",
    "AAL": "American Airlines Group Inc.",
    "LUV": "Southwest Airlines Co.",
    "CCL": "Carnival Corporation & plc",
    "RCL": "Royal Caribbean Cruises Ltd.",
    "NCLH": "Norwegian Cruise Line Holdings",
    "DASH": "DoorDash Inc.",
    "LYFT": "Lyft Inc.",
    "SNAP": "Snap Inc.",
    "PINS": "Pinterest Inc.",
    "ROKU": "Roku Inc.",
    "TWLO": "Twilio Inc.",
    "OKTA": "Okta Inc.",
    "ZS": "Zscaler Inc.",
    "MDB": "MongoDB Inc.",
    "PATH": "UiPath Inc.",
    "U": "Unity Software Inc.",
    "RBLX": "Roblox Corporation",
    "TTWO": "Take-Two Interactive Software",
    "EA": "Electronic Arts Inc.",
    "MTCH": "Match Group Inc.",
    "BMY": "Bristol-Myers Squibb Company",
    "VTRS": "Viatris Inc.",
    "ALNY": "Alnylam Pharmaceuticals Inc.",
    "BIIB": "Biogen Inc.",
    "ILMN": "Illumina Inc.",
    "HOLX": "Hologic Inc.",
    "ZBH": "Zimmer Biomet Holdings Inc.",
    "BAX": "Baxter International Inc.",
    "COO": "Cooper Companies Inc.",
    "HSIC": "Henry Schein Inc.",
    "TECH": "Bio-Techne Corporation",
    "CRL": "Charles River Laboratories",
    "MOH": "Molina Healthcare Inc.",
    "CNC": "Centene Corporation",
    "UHS": "Universal Health Services Inc.",
    "DVA": "DaVita Inc.",
    "DGX": "Quest Diagnostics Incorporated",
    "LH": "Laboratory Corporation of America",
    "APTV": "Aptiv PLC",
    "BWA": "BorgWarner Inc.",
    "LEA": "Lear Corporation",
    "GRMN": "Garmin Ltd.",
    "POOL": "Pool Corporation",
    "DPZ": "Domino's Pizza Inc.",
    "YUM": "Yum! Brands Inc.",
    "DRI": "Darden Restaurants Inc.",
    "WYNN": "Wynn Resorts Limited",
    "LVS": "Las Vegas Sands Corp.",
    "MGM": "MGM Resorts International",
    "CZR": "Caesars Entertainment Inc.",
    "EXPE": "Expedia Group Inc.",
    "TAP": "Molson Coors Beverage Company",
    "STZ": "Constellation Brands Inc.",
    "BF-B": "Brown-Forman Corporation",
    "HSY": "Hershey Company",
    "MKC": "McCormick & Company Inc.",
    "SJM": "J. M. Smucker Company",
    "CPB": "Campbell Soup Company",
    "CAG": "Conagra Brands Inc.",
    "HRL": "Hormel Foods Corporation",
    "TSN": "Tyson Foods Inc.",
    "ADM": "Archer-Daniels-Midland Company",
    "BG": "Bunge Global SA",
    "IP": "International Paper Company",
    "PKG": "Packaging Corporation of America",
    "AVY": "Avery Dennison Corporation",
    "PPG": "PPG Industries Inc.",
    "RPM": "RPM International Inc.",
    "SWK": "Stanley Black & Decker Inc.",
    "MAS": "Masco Corporation",
    "FBIN": "Fortune Brands Innovations",
    "SNA": "Snap-on Incorporated",
    "DOV": "Dover Corporation",
    "XYL": "Xylem Inc.",
    "IEX": "IDEX Corporation",
    "IR": "Ingersoll Rand Inc.",
    "TXT": "Textron Inc.",
    "HWM": "Howmet Aerospace Inc.",
    "AXON": "Axon Enterprise Inc.",
    "TDG": "TransDigm Group Incorporated",
    "CARR": "Carrier Global Corporation",
    "OTIS": "Otis Worldwide Corporation",
    "JCI": "Johnson Controls International",
    "TRMB": "Trimble Inc.",
    "KEYS": "Keysight Technologies Inc.",
    "TER": "Teradyne Inc.",
    "MPWR": "Monolithic Power Systems Inc.",
    "ON": "ON Semiconductor Corporation",
    "SWKS": "Skyworks Solutions Inc.",
    "MCHP": "Microchip Technology Inc.",
    "ADI": "Analog Devices Inc.",
    "WDC": "Western Digital Corporation",
    "STX": "Seagate Technology Holdings",
    "HPQ": "HP Inc.",
    "HPE": "Hewlett Packard Enterprise Co.",
    "DELL": "Dell Technologies Inc.",
    "PSTG": "Pure Storage Inc.",
    "NTAP": "NetApp Inc.",
    "ANSS": "ANSYS Inc.",
    "PTC": "PTC Inc.",
    "FDS": "FactSet Research Systems Inc.",
    "BR": "Broadridge Financial Solutions",
    "JKHY": "Jack Henry & Associates Inc.",
    "PAYX": "Paychex Inc.",
    "GPN": "Global Payments Inc.",
    "WU": "Western Union Company",
    "SYF": "Synchrony Financial",
    "ALLY": "Ally Financial Inc.",
    "KEY": "KeyCorp",
    "FITB": "Fifth Third Bancorp",
    "HBAN": "Huntington Bancshares Inc.",
    "RF": "Regions Financial Corporation",
    "CFG": "Citizens Financial Group Inc.",
    "MTB": "M&T Bank Corporation",
    "NTRS": "Northern Trust Corporation",
    "IVZ": "Invesco Ltd.",
    "BEN": "Franklin Resources Inc.",
    "TROW": "T. Rowe Price Group Inc.",
    "AMP": "Ameriprise Financial Inc.",
    "RJF": "Raymond James Financial Inc.",
    "LPLA": "LPL Financial Holdings Inc.",
    "CBOE": "Cboe Global Markets Inc.",
    "MKTX": "MarketAxess Holdings Inc.",
    "VRSK": "Verisk Analytics Inc.",
    "EFX": "Equifax Inc.",
    "TRU": "TransUnion",
    "EXPD": "Expeditors International",
    "CHRW": "C.H. Robinson Worldwide Inc.",
    "JBHT": "J.B. Hunt Transport Services",
    "ODFL": "Old Dominion Freight Line Inc.",
    "SAIA": "Saia Inc.",
    "PCAR": "PACCAR Inc.",
    "CMI": "Cummins Inc.",
    "FAST": "Fastenal Company",
    "GWW": "W.W. Grainger Inc.",
    "URI": "United Rentals Inc.",
    "PWR": "Quanta Services Inc.",
    "EME": "EMCOR Group Inc.",
    "LEN": "Lennar Corporation",
    "DHI": "D.R. Horton Inc.",
    "PHM": "PulteGroup Inc.",
    "NVR": "NVR Inc.",
    "TOL": "Toll Brothers Inc.",
    "FSLR": "First Solar Inc.",
    "ENPH": "Enphase Energy Inc.",
    "SEDG": "SolarEdge Technologies Inc.",
    "APA": "APA Corporation",
    "CTRA": "Coterra Energy Inc.",
    "CHRD": "Chord Energy Corporation",
    "PR": "Permian Resources Corporation",
    "MTDR": "Matador Resources Company",
    "CIVI": "Civitas Resources Inc.",
    "SM": "SM Energy Company",
    "CHK": "Expand Energy Corporation",
    "AR": "Antero Resources Corporation",
    "RRC": "Range Resources Corporation",
    "SWN": "Southwestern Energy Company",
    "NOV": "NOV Inc.",
    "HP": "Helmerich & Payne Inc.",
    "PTEN": "Patterson-UTI Energy Inc.",
    "RIG": "Transocean Ltd.",
    "VAL": "Valaris Limited",
    "DO": "Diamond Offshore Drilling",
    "TDW": "Tidewater Inc.",
    "RES": "RPC Inc.",
    "LBRT": "Liberty Energy Inc.",
    "AOS": "A. O. Smith Corporation",
    "LECO": "Lincoln Electric Holdings Inc.",
    "GNRC": "Generac Holdings Inc.",
    "PLUG": "Plug Power Inc.",
    "BE": "Bloom Energy Corporation",
    "CHPT": "ChargePoint Holdings Inc.",
    "QS": "QuantumScape Corporation",
    "LAZR": "Luminar Technologies Inc.",
    "JOBY": "Joby Aviation Inc.",
    "ACHR": "Archer Aviation Inc.",
    "IONQ": "IonQ Inc.",
    "RGTI": "Rigetti Computing Inc.",
    "QBTS": "D-Wave Quantum Inc.",
    "SOFI": "SoFi Technologies Inc.",
    "UPST": "Upstart Holdings Inc.",
    "AFRM": "Affirm Holdings Inc.",
    "NU": "Nu Holdings Ltd.",
    "GRAB": "Grab Holdings Limited",
    "CPNG": "Coupang Inc.",
    "TOST": "Toast Inc.",
    "BILL": "BILL Holdings Inc.",
    "HUBS": "HubSpot Inc.",
    "ZM": "Zoom Video Communications",
    "DOCU": "DocuSign Inc.",
    "ESTC": "Elastic N.V.",
    "CFLT": "Confluent Inc.",
    "GTLB": "GitLab Inc.",
    "HCP": "Healthpeak Properties Inc.",
    "ARE": "Alexandria Real Estate Equities",
    "BXP": "BXP Inc.",
    "KIM": "Kimco Realty Corporation",
    "REG": "Regency Centers Corporation",
    "FRT": "Federal Realty Investment Trust",
    "CPT": "Camden Property Trust",
    "EQR": "Equity Residential",
    "AVB": "AvalonBay Communities Inc.",
    "UDR": "UDR Inc.",
    "ESS": "Essex Property Trust Inc.",
    "MAA": "Mid-America Apartment Communities",
    "INVH": "Invitation Homes Inc.",
    "AMH": "American Homes 4 Rent",
    "WY": "Weyerhaeuser Company",
    "RYN": "Rayonier Inc.",
    "PCH": "PotlatchDeltic Corporation",

    # Ampliación adicional S&P 500 / Alta Liquidez
    "ACGL": "Arch Capital Group Ltd.",
    "AEE": "Ameren Corporation",
    "AES": "The AES Corporation",
    "AKAM": "Akamai Technologies Inc.",
    "ALB": "Albemarle Corporation",
    "ALGN": "Align Technology Inc.",
    "ALLE": "Allegion plc",
    "AMCR": "Amcor plc",
    "AME": "AMETEK Inc.",
    "ANET": "Arista Networks Inc.",
    "AON": "Aon plc",
    "APA": "APA Corporation",
    "APH": "Amphenol Corporation",
    "APTV": "Aptiv PLC",
    "ATO": "Atmos Energy Corporation",
    "AVY": "Avery Dennison Corporation",
    "AWK": "American Water Works Company",
    "AXON": "Axon Enterprise Inc.",
    "BALL": "Ball Corporation",
    "BBWI": "Bath & Body Works Inc.",
    "BDX": "Becton, Dickinson and Company",
    "BG": "Bunge Global SA",
    "BIO": "Bio-Rad Laboratories Inc.",
    "BKR": "Baker Hughes Company",
    "BLDR": "Builders FirstSource Inc.",
    "BR": "Broadridge Financial Solutions",
    "BRO": "Brown & Brown Inc.",
    "BSX": "Boston Scientific Corporation",
    "BWA": "BorgWarner Inc.",
    "BX": "Blackstone Inc.",
    "BXP": "BXP Inc.",
    "CAG": "Conagra Brands Inc.",
    "CAH": "Cardinal Health Inc.",
    "CARR": "Carrier Global Corporation",
    "CBOE": "Cboe Global Markets Inc.",
    "CBRE": "CBRE Group Inc.",
    "CCI": "Crown Castle Inc.",
    "CCL": "Carnival Corporation",
    "CDNS": "Cadence Design Systems",
    "CDW": "CDW Corporation",
    "CE": "Celanese Corporation",
    "CEG": "Constellation Energy Corporation",
    "CF": "CF Industries Holdings",
    "CFG": "Citizens Financial Group",
    "CHD": "Church & Dwight Co. Inc.",
    "CHRW": "C.H. Robinson Worldwide",
    "CHTR": "Charter Communications",
    "CINF": "Cincinnati Financial Corp.",
    "CLX": "The Clorox Company",
    "CMA": "Comerica Incorporated",
    "CMG": "Chipotle Mexican Grill",
    "CMI": "Cummins Inc.",
    "CMS": "CMS Energy Corporation",
    "CNC": "Centene Corporation",
    "CNP": "CenterPoint Energy Inc.",
    "COF": "Capital One Financial",
    "COO": "The Cooper Companies",
    "CPAY": "Corpay Inc.",
    "CPRT": "Copart Inc.",
    "CPT": "Camden Property Trust",
    "CRL": "Charles River Laboratories",
    "CSGP": "CoStar Group Inc.",
    "CTAS": "Cintas Corporation",
    "CTLT": "Catalent Inc.",
    "CTRA": "Coterra Energy Inc.",
    "CTSH": "Cognizant Technology Solutions",
    "CTVA": "Corteva Inc.",
    "CZR": "Caesars Entertainment",
    "DAL": "Delta Air Lines Inc.",
    "DAY": "Dayforce Inc.",
    "DD": "DuPont de Nemours Inc.",
    "DECK": "Deckers Outdoor Corporation",
    "DFS": "Discover Financial Services",
    "DG": "Dollar General Corporation",
    "DGX": "Quest Diagnostics",
    "DHI": "D.R. Horton Inc.",
    "DLR": "Digital Realty Trust",
    "DLTR": "Dollar Tree Inc.",
    "DOC": "Healthpeak Properties",
    "DOV": "Dover Corporation",
    "DOW": "Dow Inc.",
    "DPZ": "Domino's Pizza Inc.",
    "DRI": "Darden Restaurants",
    "DTE": "DTE Energy Company",
    "DUK": "Duke Energy Corporation",
    "DVA": "DaVita Inc.",
    "DVN": "Devon Energy Corporation",
    "DXCM": "DexCom Inc.",
    "EA": "Electronic Arts Inc.",
    "EBAY": "eBay Inc.",
    "ECL": "Ecolab Inc.",
    "ED": "Consolidated Edison",
    "EFX": "Equifax Inc.",
    "EG": "Everest Group Ltd.",
    "EIX": "Edison International",
    "EL": "The Estée Lauder Companies",
    "ELV": "Elevance Health Inc.",
    "EMN": "Eastman Chemical Company",
    "EMR": "Emerson Electric Co.",
    "ENPH": "Enphase Energy Inc.",
    "EOG": "EOG Resources Inc.",
    "EPAM": "EPAM Systems Inc.",
    "EQIX": "Equinix Inc.",
    "EQR": "Equity Residential",
    "EQT": "EQT Corporation",
    "ES": "Eversource Energy",
    "ESS": "Essex Property Trust",
    "ETN": "Eaton Corporation",
    "ETR": "Entergy Corporation",
    "EVRG": "Evergy Inc.",
    "EW": "Edwards Lifesciences",
    "EXC": "Exelon Corporation",
    "EXPD": "Expeditors International",
    "EXPE": "Expedia Group Inc.",
    "EXR": "Extra Space Storage Inc.",
    "FANG": "Diamondback Energy",
    "FAST": "Fastenal Company",
    "FCX": "Freeport-McMoRan Inc.",
    "FDS": "FactSet Research Systems",
    "FDX": "FedEx Corporation",
    "FE": "FirstEnergy Corp.",
    "FFIV": "F5 Inc.",
    "FICO": "Fair Isaac Corporation",
    "FIS": "Fidelity National Info",
    "FITB": "Fifth Third Bancorp",
    "FMC": "FMC Corporation",
    "FOX": "Fox Corporation (Class B)",
    "FOXA": "Fox Corporation (Class A)",
    "FRT": "Federal Realty Investment",
    "FSLR": "First Solar Inc.",
    "FTNT": "Fortinet Inc.",
    "FTV": "Fortive Corporation",
    "GD": "General Dynamics",
    "GDDY": "GoDaddy Inc.",
    "GEHC": "GE HealthCare Technologies",
    "GEN": "Gen Digital Inc.",
    "GEV": "GE Vernova Inc.",
    "GILD": "Gilead Sciences Inc.",
    "GIS": "General Mills Inc.",
    "GL": "Globe Life Inc.",
    "GLW": "Corning Incorporated",
    "GM": "General Motors Company",
    "GNRC": "Generac Holdings Inc.",
    "GPC": "Genuine Parts Company",
    "GPN": "Global Payments Inc.",
    "GRMN": "Garmin Ltd.",
    "GWW": "W.W. Grainger Inc.",
    "HAL": "Halliburton Company",
    "HAS": "Hasbro Inc.",
    "HBAN": "Huntington Bancshares",
    "HCA": "HCA Healthcare Inc.",
    "HES": "Hess Corporation",
    "HIG": "The Hartford Financial Services",
    "HII": "Huntington Ingalls Industries",
    "HLT": "Hilton Worldwide",
    "HOLX": "Hologic Inc.",
    "HPE": "Hewlett Packard Enterprise",
    "HPQ": "HP Inc.",
    "HRL": "Hormel Foods Corporation",
    "HSIC": "Henry Schein Inc.",
    "HST": "Host Hotels & Resorts",
    "HSY": "The Hershey Company",
    "HUBB": "Hubbell Incorporated",
    "HUM": "Humana Inc.",
    "HWM": "Howmet Aerospace Inc.",
    "ICE": "Intercontinental Exchange",
    "IDXX": "IDEXX Laboratories",
    "IEX": "IDEX Corporation",
    "IFF": "International Flavors & Fragrances",
    "INCY": "Incyte Corporation",
    "INVH": "Invitation Homes Inc.",
    "IP": "International Paper",
    "IPG": "The Interpublic Group",
    "IQV": "IQVIA Holdings Inc.",
    "IR": "Ingersoll Rand Inc.",
    "IRM": "Iron Mountain Incorporated",
    "ISRG": "Intuitive Surgical",
    "IT": "Gartner Inc.",
    "ITW": "Illinois Tool Works",
    "IVZ": "Invesco Ltd.",
    "J": "Jacobs Solutions Inc.",
    "JBHT": "J.B. Hunt Transport",
    "JBL": "Jabil Inc.",
    "JCI": "Johnson Controls",
    "JKHY": "Jack Henry & Associates",
    "JNPR": "Juniper Networks Inc.",
    "K": "Kellanova",
    "KDP": "Keurig Dr Pepper Inc.",
    "KEY": "KeyCorp",
    "KEYS": "Keysight Technologies",
    "KHC": "The Kraft Heinz Company",
    "KIM": "Kimco Realty Corporation",
    "KKR": "KKR & Co. Inc.",
    "KLAC": "KLA Corporation",
    "KMB": "Kimberly-Clark Corporation",
    "KMI": "Kinder Morgan Inc.",
    "KMX": "CarMax Inc.",
    "KR": "The Kroger Co.",
    "KVUE": "Kenvue Inc.",
    "L": "Loews Corporation",
    "LDOS": "Leidos Holdings Inc.",
    "LEN": "Lennar Corporation",
    "LH": "Labcorp Holdings Inc.",
    "LHX": "L3Harris Technologies",
    "LIN": "Linde plc",
    "LKQ": "LKQ Corporation",
    "LMT": "Lockheed Martin",
    "LNT": "Alliant Energy Corporation",
    "LOW": "Lowe's Companies",
    "LRCX": "Lam Research",
    "LULU": "Lululemon Athletica",
    "LUV": "Southwest Airlines",
    "LVS": "Las Vegas Sands",
    "LW": "Lamb Weston Holdings",
    "LYB": "LyondellBasell Industries",
    "LYV": "Live Nation Entertainment",
    "MAA": "Mid-America Apartment",
    "MAR": "Marriott International",
    "MAS": "Masco Corporation",
    "MCD": "McDonald's Corporation",
    "MCHP": "Microchip Technology",
    "MCK": "McKesson Corporation",
    "MCO": "Moody's Corporation",
    "MDLZ": "Mondelez International",
    "MDT": "Medtronic plc",
    "MET": "MetLife Inc.",
    "MGM": "MGM Resorts International",
    "MHK": "Mohawk Industries Inc.",
    "MKC": "McCormick & Company",
    "MKTX": "MarketAxess Holdings",
    "MLM": "Martin Marietta Materials",
    "MMC": "Marsh & McLennan",
    "MMM": "3M Company",
    "MNST": "Monster Beverage Corporation",
    "MO": "Altria Group Inc.",
    "MOH": "Molina Healthcare",
    "MOS": "The Mosaic Company",
    "MPC": "Marathon Petroleum",
    "MPWR": "Monolithic Power Systems",
    "MRK": "Merck & Co. Inc.",
    "MRNA": "Moderna Inc.",
    "MRO": "Marathon Oil Corporation",
    "MSCI": "MSCI Inc.",
    "MSI": "Motorola Solutions Inc.",
    "MTB": "M&T Bank Corporation",
    "MTCH": "Match Group Inc.",
    "MTD": "Mettler-Toledo",
    "MU": "Micron Technology",
    "NCLH": "Norwegian Cruise Line",
    "NDAQ": "Nasdaq Inc.",
    "NDSN": "Nordson Corporation",
    "NEE": "NextEra Energy",
    "NEM": "Newmont Corporation",
    "NI": "NiSource Inc.",
    "NKE": "NIKE Inc.",
    "NOC": "Northrop Grumman",
    "NOW": "ServiceNow Inc.",
    "NRG": "NRG Energy Inc.",
    "NSC": "Norfolk Southern",
    "NTAP": "NetApp Inc.",
    "NTRS": "Northern Trust",
    "NUE": "Nucor Corporation",
    "NVR": "NVR Inc.",
    "NWS": "News Corporation (Class B)",
    "NWSA": "News Corporation (Class A)",
    "NXPI": "NXP Semiconductors N.V.",
    "O": "Realty Income",
    "ODFL": "Old Dominion Freight Line",
    "OKE": "ONEOK Inc.",
    "OMC": "Omnicom Group Inc.",
    "ON": "ON Semiconductor",
    "ORLY": "O'Reilly Automotive",
    "OTIS": "Otis Worldwide",
    "OXY": "Occidental Petroleum",
    "PANW": "Palo Alto Networks",
    "PARA": "Paramount Global",
    "PAYC": "Paycom Software Inc.",
    "PAYX": "Paychex Inc.",
    "PCAR": "PACCAR Inc.",
    "PCG": "PG&E Corporation",
    "PEG": "Public Service Enterprise",
    "PEP": "PepsiCo Inc.",
    "PFG": "Principal Financial Group",
    "PGR": "Progressive Corporation",
    "PH": "Parker-Hannifin",
    "PHM": "PulteGroup Inc.",
    "PKG": "Packaging Corporation",
    "PLD": "Prologis Inc.",
    "PM": "Philip Morris International",
    "PNC": "PNC Financial Services",
    "PNR": "Pentair plc",
    "PNW": "Pinnacle West Capital",
    "PODD": "Insulet Corporation",
    "POOL": "Pool Corporation",
    "PPG": "PPG Industries",
    "PPL": "PPL Corporation",
    "PRU": "Prudential Financial",
    "PSA": "Public Storage",
    "PSX": "Phillips 66",
    "PTC": "PTC Inc.",
    "PWR": "Quanta Services",
    "PYPL": "PayPal Holdings",
    "QRVO": "Qorvo Inc.",
    "RCL": "Royal Caribbean",
    "REG": "Regency Centers",
    "REGN": "Regeneron Pharmaceuticals",
    "RF": "Regions Financial",
    "RJF": "Raymond James Financial",
    "RL": "Ralph Lauren Corporation",
    "RMD": "ResMed Inc.",
    "ROK": "Rockwell Automation",
    "ROL": "Rollins Inc.",
    "ROP": "Roper Technologies Inc.",
    "ROST": "Ross Stores Inc.",
    "RSG": "Republic Services",
    "RTX": "RTX Corporation",
    "RVTY": "Revvity Inc.",
    "SBAC": "SBA Communications Corp.",
    "SBUX": "Starbucks Corporation",
    "SCHW": "Charles Schwab",
    "SHW": "Sherwin-Williams",
    "SJM": "J. M. Smucker",
    "SLB": "SLB",
    "SMCI": "Super Micro Computer",
    "SNA": "Snap-on Incorporated",
    "SNPS": "Synopsys Inc.",
    "SO": "Southern Company",
    "SOLV": "Solventum Corporation",
    "SPG": "Simon Property Group",
    "SPGI": "S&P Global Inc.",
    "SRE": "Sempra",
    "STE": "STERIS plc",
    "STLD": "Steel Dynamics",
    "STT": "State Street",
    "STX": "Seagate Technology",
    "STZ": "Constellation Brands",
    "SWK": "Stanley Black & Decker",
    "SWKS": "Skyworks Solutions",
    "SYF": "Synchrony Financial",
    "SYK": "Stryker Corporation",
    "SYY": "Sysco Corporation",
    "T": "AT&T Inc.",
    "TAP": "Molson Coors",
    "TDG": "TransDigm Group",
    "TDY": "Teledyne Technologies",
    "TECH": "Bio-Techne",
    "TEL": "TE Connectivity plc",
    "TER": "Teradyne Inc.",
    "TFC": "Truist Financial",
    "TFX": "Teleflex Incorporated",
    "TGT": "Target Corporation",
    "TJX": "TJX Companies",
    "TMO": "Thermo Fisher Scientific",
    "TMUS": "T-Mobile US Inc.",
    "TPR": "Tapestry Inc.",
    "TRGP": "Targa Resources",
    "TRMB": "Trimble Inc.",
    "TROW": "T. Rowe Price",
    "TRV": "Travelers Companies",
    "TSCO": "Tractor Supply Company",
    "TSN": "Tyson Foods",
    "TT": "Trane Technologies plc",
    "TTWO": "Take-Two Interactive",
    "TXN": "Texas Instruments",
    "TXT": "Textron Inc.",
    "TYL": "Tyler Technologies Inc.",
    "UAL": "United Airlines",
    "UBER": "Uber Technologies",
    "UDR": "UDR Inc.",
    "UHS": "Universal Health Services",
    "ULTA": "Ulta Beauty Inc.",
    "UNH": "UnitedHealth Group",
    "UNP": "Union Pacific",
    "UPS": "United Parcel Service",
    "URI": "United Rentals",
    "USB": "U.S. Bancorp",
    "V": "Visa Inc.",
    "VICI": "VICI Properties",
    "VLO": "Valero Energy",
    "VLTO": "Veralto Corporation",
    "VMC": "Vulcan Materials",
    "VRSK": "Verisk Analytics",
    "VRSN": "VeriSign Inc.",
    "VRTX": "Vertex Pharmaceuticals",
    "VST": "Vistra Corp.",
    "VTR": "Ventas Inc.",
    "VTRS": "Viatris Inc.",
    "VZ": "Verizon Communications",
    "WAB": "Westinghouse Air Brake Tech",
    "WAT": "Waters Corporation",
    "WBA": "Walgreens Boots Alliance",
    "WBD": "Warner Bros. Discovery",
    "WDC": "Western Digital",
    "WEC": "WEC Energy Group",
    "WELL": "Welltower Inc.",
    "WFC": "Wells Fargo",
    "WM": "Waste Management",
    "WMB": "Williams Companies",
    "WMT": "Walmart Inc.",
    "WRB": "W. R. Berkley Corporation",
    "WST": "West Pharmaceutical Services",
    "WTW": "Willis Towers Watson",
    "WY": "Weyerhaeuser Company",
    "WYNN": "Wynn Resorts",
    "XEL": "Xcel Energy",
    "XOM": "Exxon Mobil",
    "XYL": "Xylem Inc.",
    "YUM": "Yum! Brands",
    "ZBH": "Zimmer Biomet",
    "ZBRA": "Zebra Technologies",
    "ZTS": "Zoetis Inc.",
}

def construir_diccionario_maestro():
    top10 = dict(list(TOP_10_CRIPTOS.items())[:10])
    bolsa500 = dict(list(BOLSA_EEUU_500.items())[:500])
    maestro = {}
    maestro.update(top10)
    for k, v in bolsa500.items():
        if k not in maestro:
            maestro[k] = v
    return maestro

diccionario_activos = construir_diccionario_maestro()
lista_tickers = list(diccionario_activos.keys())
lista_top10_criptos = list(TOP_10_CRIPTOS.keys())[:10]
lista_bolsa_300 = [k for k in list(BOLSA_EEUU_500.keys())[:300] if k not in TOP_10_CRIPTOS]
lista_bolsa_500 = [k for k in list(BOLSA_EEUU_500.keys())[:500] if k not in TOP_10_CRIPTOS]

# =========================================================================
# FUNCIONES DE EXTRACCIÓN Y LIMPIEZA DE DATOS
# =========================================================================
def limpiar_serie(s):
    if isinstance(s, pd.DataFrame):
        return s.iloc[:, 0]
    return s

def extraer_valor_seguro(serie_o_valor):
    try:
        if isinstance(serie_o_valor, pd.DataFrame):
            val = serie_o_valor.iloc[-1, 0]
        elif isinstance(serie_o_valor, pd.Series):
            val = serie_o_valor.iloc[-1]
        else:
            val = serie_o_valor
        return float(val) if pd.notna(val) else 0.0
    except Exception:
        return 0.0

@st.cache_data(ttl=300)
def descargar_datos(ticker, intervalo="1d", periodo="6mo"):
    try:
        if intervalo == "4h":
            df = yf.download(ticker, period="60d", interval="1h", progress=False)
            if df is None or df.empty:
                return None
            if isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            df_4h = df.resample("4h").agg({
                "Open": "first",
                "High": "max",
                "Low": "min",
                "Close": "last",
                "Volume": "sum"
            }).dropna()
            return df_4h
        elif intervalo == "1w":
            df = yf.download(ticker, period="5y", interval="1wk", progress=False)
            if df is not None and not df.empty and isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            return df
        else:
            df = yf.download(ticker, period=periodo, interval=intervalo, progress=False)
            if df is not None and not df.empty and isinstance(df.columns, pd.MultiIndex):
                df.columns = df.columns.get_level_values(0)
            return df
    except Exception:
        return None

@st.cache_data(ttl=600)
def obtener_cnn_fear_greed_completo():
    resultado = {
        "score": None,
        "rating": "N/D",
        "timestamp": "N/D",
        "previous_close": None,
        "one_week_ago": None,
        "one_month_ago": None,
        "one_year_ago": None,
        "componentes": [],
        "historico_df": pd.DataFrame(),
        "ok": False
    }
    try:
        url = "https://production.dataviz.cnn.io/index/fearandgreed/graphdata"
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/128.0.0.0 Safari/537.36",
            "Accept": "application/json, text/plain, */*",
            "Referer": "https://www.cnn.com/markets/fear-and-greed",
            "Origin": "https://www.cnn.com"
        }
        resp = requests.get(url, headers=headers, timeout=10)
        resp.raise_for_status()
        data = resp.json()

        fg = data.get("fear_and_greed", {})
        if fg:
            resultado["score"] = round(float(fg.get("score")), 2) if fg.get("score") is not None else None
            resultado["rating"] = str(fg.get("rating", "N/D")).title()
            resultado["timestamp"] = str(fg.get("timestamp", "N/D"))
            resultado["previous_close"] = round(float(fg.get("previous_close")), 2) if fg.get("previous_close") is not None else None
            resultado["one_week_ago"] = round(float(fg.get("one_week_ago")), 2) if fg.get("one_week_ago") is not None else None
            resultado["one_month_ago"] = round(float(fg.get("one_month_ago")), 2) if fg.get("one_month_ago") is not None else None
            resultado["one_year_ago"] = round(float(fg.get("one_year_ago")), 2) if fg.get("one_year_ago") is not None else None
            resultado["ok"] = resultado["score"] is not None

        claves_indicadores = [
            ("market_momentum_sp500", "Market Momentum (S&P 500 vs 125-DMA)"),
            ("stock_price_strength", "Stock Price Strength (NYSE 52-Wk Highs/Lows)"),
            ("stock_price_breadth", "Stock Price Breadth (McClellan Volume)"),
            ("put_call_options", "Put and Call Options (5-Day Put/Call Ratio)"),
            ("market_volatility_vix", "Market Volatility (VIX vs 50-DMA)"),
            ("junk_bond_demand", "Junk Bond Demand (Yield Spread)"),
            ("safe_haven_demand", "Safe Haven Demand (Stocks vs Bonds)"),
        ]
        for clave, etiqueta in claves_indicadores:
            bloque = data.get(clave)
            if isinstance(bloque, dict):
                val_ind = bloque.get("score")
                rat_ind = bloque.get("rating", "N/D")
                resultado["componentes"].append({
                    "Indicador CNN": etiqueta,
                    "Puntaje (0-100)": round(float(val_ind), 2) if val_ind is not None else "N/D",
                    "Estado": str(rat_ind).title()
                })

        hist_data = data.get("fear_and_greed_historical", {}).get("data", [])
        if hist_data:
            df_h = pd.DataFrame(hist_data)
            if "x" in df_h.columns and "y" in df_h.columns:
                df_h["Fecha"] = pd.to_datetime(df_h["x"], unit="ms", utc=True).dt.tz_convert("America/New_York")
                df_h["Score"] = pd.to_numeric(df_h["y"], errors="coerce")
                df_h = df_h.dropna(subset=["Fecha", "Score"]).sort_values("Fecha")
                df_h["Rating"] = df_h["rating"].astype(str).str.title() if "rating" in df_h.columns else "N/D"
                resultado["historico_df"] = df_h[["Fecha", "Score", "Rating"]]

    except Exception:
        resultado["ok"] = False

    return resultado

@st.cache_data(ttl=600)
def obtener_cripto_fear_greed_completo():
    out = {
        "score": None,
        "rating": "N/D",
        "prev_val": None,
        "week_val": None,
        "month_val": None,
        "historico_df": pd.DataFrame(),
        "ok": False
    }
    try:
        r = requests.get("https://api.alternative.me/fng/?limit=31", timeout=10)
        r.raise_for_status()
        items = r.json().get("data", [])
        if items:
            out["score"] = int(items[0]["value"])
            out["rating"] = str(items[0]["value_classification"]).title()
            out["ok"] = True
            if len(items) > 1:
                out["prev_val"] = int(items[1]["value"])
            if len(items) > 7:
                out["week_val"] = int(items[7]["value"])
            if len(items) >= 30:
                out["month_val"] = int(items[-1]["value"])

            filas = []
            for it in reversed(items):
                ts = int(it.get("timestamp", 0))
                dt = pd.to_datetime(ts, unit="s", utc=True).tz_convert("America/New_York")
                val = float(it.get("value", np.nan))
                cls = str(it.get("value_classification", "N/D")).title()
                if pd.notna(val):
                    filas.append({"Fecha": dt, "Score": val, "Rating": cls})
            if filas:
                out["historico_df"] = pd.DataFrame(filas)
    except Exception:
        out["ok"] = False
    return out

@st.cache_data(ttl=300)
def obtener_flujo_compradores_vendedores_real():
    datos = {
        "fuente_ls": "N/D",
        "long_pct": None,
        "short_pct": None,
        "ls_ratio": None,
        "muestra_velas": [],
        "ok": False
    }
    try:
        url_ls = "https://fapi.binance.com/futures/data/globalLongShortAccountRatio?symbol=BTCUSDT&period=1h&limit=1"
        r_ls = requests.get(url_ls, timeout=6)
        if r_ls.status_code == 200:
            arr = r_ls.json()
            if arr and isinstance(arr, list):
                row = arr[0]
                long_r = float(row.get("longAccount", 0))
                short_r = float(row.get("shortAccount", 0))
                if (long_r + short_r) > 0:
                    total_r = long_r + short_r
                    datos["long_pct"] = round((long_r / total_r) * 100, 2)
                    datos["short_pct"] = round((short_r / total_r) * 100, 2)
                    datos["ls_ratio"] = round(float(row.get("longShortRatio", long_r / max(short_r, 1e-9))), 3)
                    datos["fuente_ls"] = "Binance Futures Global Long/Short (BTCUSDT 1H)"
                    datos["ok"] = True
    except Exception:
        pass

    activos_flujo = ["BTC-USD", "SPY", "QQQ", "NVDA", "GLD"]
    for tk in activos_flujo:
        df_f = descargar_datos(tk, intervalo="1d", periodo="1mo")
        if df_f is not None and len(df_f) >= 2:
            opn = limpiar_serie(df_f["Open"])
            cls = limpiar_serie(df_f["Close"])
            vol = limpiar_serie(df_f["Volume"])
            alcistas = int((cls > opn).sum())
            bajistas = int((cls < opn).sum())
            total_v = max(alcistas + bajistas, 1)
            pct_alc = round((alcistas / total_v) * 100, 1)
            pct_baj = round((bajistas / total_v) * 100, 1)

            mask_up = cls > opn
            mask_dn = cls < opn
            vol_up = float(vol[mask_up].sum()) if mask_up.any() else 0.0
            vol_dn = float(vol[mask_dn].sum()) if mask_dn.any() else 0.0
            vol_tot = vol_up + vol_dn
            pct_vol_up = round((vol_up / vol_tot) * 100, 1) if vol_tot > 0 else None
            pct_vol_dn = round((vol_dn / vol_tot) * 100, 1) if vol_tot > 0 else None

            datos["muestra_velas"].append({
                "Activo": tk,
                "Velas Alcistas (1M)": f"{pct_alc}% ({alcistas})",
                "Velas Bajistas (1M)": f"{pct_baj}% ({bajistas})",
                "Volumen Velas Alcistas": f"{pct_vol_up}%" if pct_vol_up is not None else "N/D",
                "Volumen Velas Bajistas": f"{pct_vol_dn}%" if pct_vol_dn is not None else "N/D",
            })

    return datos

@st.cache_data(ttl=600)
def obtener_sentimiento_mercado():
    cnn_data = obtener_cnn_fear_greed_completo()
    cripto_data = obtener_cripto_fear_greed_completo()
    return {
        "crypto": cripto_data,
        "cnn": cnn_data
    }

# =========================================================================
# CÁLCULO DE INDICADORES TÉCNICOS, MEDIAS SIMPLES (MA) Y DIVERGENCIAS
# =========================================================================
def calcular_indicadores(df):
    if df is None or len(df) < 30:
        return None

    df = df.copy()
    close = limpiar_serie(df["Close"])
    high = limpiar_serie(df["High"])
    low = limpiar_serie(df["Low"])

    # EMAs para módulos 1-6
    df["EMA_10"] = close.ewm(span=10, adjust=False).mean()
    df["EMA_55"] = close.ewm(span=55, adjust=False).mean()
    df["EMA_200"] = close.ewm(span=200, adjust=False).mean()

    # Medias Móviles Simples (MA 20, 40, 100 y 200) para Módulo 7 (Atención Urgente)
    df["MA_20"] = close.rolling(window=20).mean()
    df["MA_40"] = close.rolling(window=40).mean()
    df["MA_100"] = close.rolling(window=100).mean()
    df["MA_200"] = close.rolling(window=200).mean()

    # RSI (14) suavizado Wilder
    delta = close.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1/14, min_periods=14, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    df["RSI"] = (100 - (100 / (1 + rs))).fillna(50.0)

    # Squeeze Momentum Indicator
    basis = close.rolling(window=20).mean()
    dev = 2.0 * close.rolling(window=20).std()
    upper_bb = basis + dev
    lower_bb = basis - dev

    tr1 = high - low
    tr2 = (high - close.shift(1)).abs()
    tr3 = (low - close.shift(1)).abs()
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    atr = tr.rolling(window=20).mean()
    upper_kc = basis + 1.5 * atr
    lower_kc = basis - 1.5 * atr

    df["Squeeze_On"] = (lower_bb > lower_kc) & (upper_bb < upper_kc)

    highest_high = high.rolling(window=20).max()
    lowest_low = low.rolling(window=20).min()
    avg_hl = (highest_high + lowest_low) / 2.0
    avg_mid = (avg_hl + basis) / 2.0
    val_source = close - avg_mid

    def linreg_last(x):
        if np.isnan(x).any():
            return np.nan
        idx = np.arange(len(x))
        slope, intercept = np.polyfit(idx, x, 1)
        return intercept + slope * (len(x) - 1)

    df["SQZ_MOM"] = val_source.rolling(window=20).apply(linreg_last, raw=True).fillna(0.0)
    return df

def detectar_divergencias(df):
    if df is None or len(df) < 35:
        return "Sin datos", "Sin datos", "NEUTRAL"

    close = limpiar_serie(df["Close"]).values
    rsi = limpiar_serie(df["RSI"]).values
    sqz = limpiar_serie(df["SQZ_MOM"]).values

    p_rec_min, p_prev_min = np.min(close[-10:]), np.min(close[-25:-10])
    r_rec_min, r_prev_min = np.min(rsi[-10:]), np.min(rsi[-25:-10])
    s_rec_min, s_prev_min = np.min(sqz[-10:]), np.min(sqz[-25:-10])

    p_rec_max, p_prev_max = np.max(close[-10:]), np.max(close[-25:-10])
    r_rec_max, r_prev_max = np.max(rsi[-10:]), np.max(rsi[-25:-10])
    s_rec_max, s_prev_max = np.max(sqz[-10:]), np.max(sqz[-25:-10])

    div = "Ninguna"
    triv = "Ninguna"
    senal = "NEUTRAL"

    if p_rec_min < p_prev_min and r_rec_min > r_prev_min:
        div = "Alcista (RSI)"
        senal = "COMPRA"
        if s_rec_min > s_prev_min:
            triv = "Trivergencia Alcista"
    elif p_rec_max > p_prev_max and r_rec_max < r_prev_max:
        div = "Bajista (RSI)"
        senal = "VENTA"
        if s_rec_max < s_prev_max:
            triv = "Trivergencia Bajista"
    else:
        if rsi[-1] <= 30:
            senal = "COMPRA (Sobreventa)"
        elif rsi[-1] >= 70:
            senal = "VENTA (Sobrecompra)"

    return div, triv, senal

# =========================================================================
# FUNCIÓN DE GRÁFICO INSTITUCIONAL (MÓDULOS 1-6)
# =========================================================================
def mostrar_grafico_institucional(ticker_sym, nombre_activo, intervalo="1d"):
    periodo_map = {"1h": "1mo", "4h": "2mo", "1d": "6mo", "1w": "2y"}
    df = descargar_datos(ticker_sym, intervalo=intervalo, periodo=periodo_map.get(intervalo, "6mo"))
    df_ind = calcular_indicadores(df)

    if df_ind is None or df_ind.empty:
        st.warning(f"No se pudieron cargar velas suficientes para {ticker_sym} en {intervalo}.")
        return

    fig = make_subplots(
        rows=3, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.04,
        row_heights=[0.55, 0.22, 0.23],
        subplot_titles=(
            f"{nombre_activo} ({ticker_sym}) — {intervalo.upper()}",
            "RSI (14)",
            "Squeeze Momentum"
        )
    )

    fig.add_trace(go.Candlestick(
        x=df_ind.index,
        open=df_ind["Open"], high=df_ind["High"],
        low=df_ind["Low"], close=df_ind["Close"],
        name="Precio"
    ), row=1, col=1)

    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["EMA_10"], line=dict(color="#ff3b30", width=1.4), name="EMA 10"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["EMA_55"], line=dict(color="#ffd700", width=1.6), name="EMA 55"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["EMA_200"], line=dict(color="#ffffff", width=1.8), name="EMA 200"), row=1, col=1)

    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["RSI"], line=dict(color="#00f2fe", width=1.6), name="RSI 14"), row=2, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)

    mom = df_ind["SQZ_MOM"]
    mom_prev = mom.shift(1).fillna(0)
    colores_sqz = [
        "#00e676" if (v >= 0 and v >= p) else
        "#1b5e20" if (v >= 0 and v < p) else
        "#ff5252" if (v < 0 and v <= p) else
        "#b71c1c"
        for v, p in zip(mom, mom_prev)
    ]
    fig.add_trace(go.Bar(x=df_ind.index, y=mom, marker_color=colores_sqz, name="Squeeze Mom"), row=3, col=1)

    fig.update_layout(
        height=760,
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        showlegend=True,
        margin=dict(l=20, r=20, t=50, b=20)
    )
    st.plotly_chart(fig, use_container_width=True)

# =========================================================================
# FUNCIÓN DE GRÁFICO CON MEDIAS SIMPLES (MA 20, 40, 100 Y 200) PARA MÓDULO 7
# =========================================================================
def mostrar_grafico_ma_urgente(ticker_sym, nombre_activo, intervalo="1d"):
    periodo_map = {"1d": "1y", "1w": "5y"}
    df = descargar_datos(ticker_sym, intervalo=intervalo, periodo=periodo_map.get(intervalo, "1y"))
    df_ind = calcular_indicadores(df)

    if df_ind is None or df_ind.empty:
        st.warning(f"No se pudieron cargar velas suficientes para {ticker_sym} en {intervalo}.")
        return

    fig = make_subplots(
        rows=2, cols=1,
        shared_xaxes=True,
        vertical_spacing=0.05,
        row_heights=[0.72, 0.28],
        subplot_titles=(
            f"{nombre_activo} ({ticker_sym}) — {intervalo.upper()} | MA 20, 40, 100 y 200",
            "RSI (14)"
        )
    )

    fig.add_trace(go.Candlestick(
        x=df_ind.index,
        open=df_ind["Open"], high=df_ind["High"],
        low=df_ind["Low"], close=df_ind["Close"],
        name="Precio"
    ), row=1, col=1)

    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["MA_20"], line=dict(color="#00e5ff", width=1.4), name="MA 20"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["MA_40"], line=dict(color="#ffb300", width=1.5), name="MA 40"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["MA_100"], line=dict(color="#ab47bc", width=1.8), name="MA 100"), row=1, col=1)
    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["MA_200"], line=dict(color="#ffffff", width=2.2), name="MA 200"), row=1, col=1)

    fig.add_trace(go.Scatter(x=df_ind.index, y=df_ind["RSI"], line=dict(color="#00f2fe", width=1.6), name="RSI 14"), row=2, col=1)
    fig.add_hline(y=70, line_dash="dash", line_color="red", row=2, col=1)
    fig.add_hline(y=30, line_dash="dash", line_color="green", row=2, col=1)

    fig.update_layout(
        height=700,
        template="plotly_dark",
        xaxis_rangeslider_visible=False,
        showlegend=True,
        margin=dict(l=20, r=20, t=50, b=20)
    )
    st.plotly_chart(fig, use_container_width=True)

# =========================================================================
# BARRA LATERAL Y SENTIMIENTO GLOBAL
# =========================================================================
st.sidebar.title("🧭 Navegación Pro")
modulo = st.sidebar.radio(
    "Selecciona un Módulo:",
    [
        "1. 🔍 Escáner Cuantitativo General",
        "2. ⚡ Detector de Divergencias & Extremos",
        "3. 🎯 Confluencia Multitemporal & Gráfico Pro",
        "4. 🌡️ Termómetro de Sentimiento (CNN & Cripto)",
        "5. 🔎 Búsqueda de Activo Individual",
        "6. 📈 Opciones & Flujo Institucional (Smart Money)",
        "7. 🚨 Detección de Activos - Atención Urgente"
    ]
)

sentimiento = obtener_sentimiento_mercado()
cnn_info = sentimiento["cnn"]
cripto_info = sentimiento["crypto"]

st.sidebar.markdown("---")
st.sidebar.subheader("🌐 Sentimiento Global")
if cripto_info["ok"] and cripto_info["score"] is not None:
    st.sidebar.metric("Cripto Fear & Greed", f"{cripto_info['score']}/100", cripto_info["rating"])
else:
    st.sidebar.metric("Cripto Fear & Greed", "N/D", "Sin respuesta API")

if cnn_info["ok"] and cnn_info["score"] is not None:
    st.sidebar.metric("CNN Fear & Greed (Bolsa)", f"{cnn_info['score']}/100", cnn_info["rating"])
else:
    st.sidebar.metric("CNN Fear & Greed (Bolsa)", "N/D", "Sin respuesta CNN")

st.sidebar.caption(f"Universo activo: {len(lista_top10_criptos)} Criptos Top + {len(lista_bolsa_500)} Bolsa EE. UU.")

st.title("📊 Sistema de Inteligencia Financiera Pro")

# =========================================================================
# MÓDULO 1: ESCÁNER CUANTITATIVO GENERAL
# =========================================================================
if modulo == "1. 🔍 Escáner Cuantitativo General":
    st.subheader("🔍 Escáner Cuantitativo General (Top 10 Cripto + Bolsa EE. UU.)")
    col1, col2, col3 = st.columns(3)
    with col1:
        tf_m1 = st.selectbox("Temporalidad de Análisis:", ["1h", "4h", "1d", "1w"], index=2)
    with col2:
        segmento_m1 = st.selectbox("Segmento de Mercado:", ["Todo (Top 10 Cripto + 300 Bolsa)", "Solo Bolsa EE. UU. (300)", "Solo Top 10 Criptomonedas"], index=0)
    with col3:
        limite_m1 = st.slider("Cantidad de activos a escanear:", 10, len(lista_tickers), min(100, len(lista_tickers)))

    if segmento_m1 == "Solo Bolsa EE. UU. (300)":
        base_m1 = lista_bolsa_300
    elif segmento_m1 == "Solo Top 10 Criptomonedas":
        base_m1 = lista_top10_criptos
    else:
        base_m1 = lista_tickers

    if st.button("▶️ Iniciar Escaneo Cuantitativo"):
        resultados_m1 = []
        prog = st.progress(0)
        sub_lista = base_m1[:limite_m1]

        for i, tk in enumerate(sub_lista):
            df_raw = descargar_datos(tk, intervalo=tf_m1, periodo="6mo")
            df_ind = calcular_indicadores(df_raw)
            if df_ind is not None and not df_ind.empty:
                precio = extraer_valor_seguro(df_ind["Close"])
                rsi_v = extraer_valor_seguro(df_ind["RSI"])
                div_t, triv_t, senal_t = detectar_divergencias(df_ind)
                clase_act = "Cripto (Top 10)" if tk in lista_top10_criptos else "Bolsa EE. UU."
                resultados_m1.append({
                    "Símbolo": tk,
                    "Activo": diccionario_activos[tk],
                    "Clase": clase_act,
                    "Precio": round(precio, 4),
                    "RSI (14)": round(rsi_v, 2),
                    "Divergencia": div_t,
                    "Trivergencia": triv_t,
                    "Señal": senal_t
                })
            prog.progress((i + 1) / max(len(sub_lista), 1))
        prog.empty()
        st.session_state["df_m1"] = pd.DataFrame(resultados_m1)

    if "df_m1" in st.session_state and not st.session_state["df_m1"].empty:
        df_show_m1 = st.session_state["df_m1"]
        st.dataframe(df_show_m1, use_container_width=True)
        sel_m1 = st.selectbox("Inspeccionar gráfico del activo:", df_show_m1["Símbolo"].tolist())
        if sel_m1:
            mostrar_grafico_institucional(sel_m1, diccionario_activos[sel_m1], intervalo=tf_m1)

# =========================================================================
# MÓDULO 2: DETECTOR DE DIVERGENCIAS & SOBRECOMPRA/SOBREVENTA
# =========================================================================
elif modulo == "2. ⚡ Detector de Divergencias & Extremos":
    st.subheader("⚡ Detector de Divergencias y Extremos (4H, 1D y 1W)")
    col_2a, col_2b = st.columns(2)
    with col_2a:
        seg_m2 = st.selectbox("Segmento a escanear:", ["Todo (Top 10 Cripto + Bolsa EE. UU.)", "Solo Bolsa EE. UU.", "Solo Top 10 Criptomonedas"], index=0, key="seg_m2")
    with col_2b:
        limite_m2 = st.slider("Activos a analizar:", 15, len(lista_tickers), min(120, len(lista_tickers)), key="lim_m2")

    base_m2 = lista_bolsa_300 if seg_m2 == "Solo Bolsa EE. UU." else (lista_top10_criptos if seg_m2 == "Solo Top 10 Criptomonedas" else lista_tickers)

    if st.button("⚡ Escanear Extremos y Confluencias"):
        triple_conf, ext_1d, ext_1w = [], [], []
        prog2 = st.progress(0)
        sub2 = base_m2[:limite_m2]

        for i, tk in enumerate(sub2):
            d4 = calcular_indicadores(descargar_datos(tk, "4h", "1mo"))
            d1 = calcular_indicadores(descargar_datos(tk, "1d", "3mo"))
            dw = calcular_indicadores(descargar_datos(tk, "1w", "1y"))

            r4 = extraer_valor_seguro(d4["RSI"]) if d4 is not None else 50.0
            r1 = extraer_valor_seguro(d1["RSI"]) if d1 is not None else 50.0
            rw = extraer_valor_seguro(dw["RSI"]) if dw is not None else 50.0
            precio = extraer_valor_seguro(d1["Close"]) if d1 is not None else 0.0

            fila = {
                "Símbolo": tk,
                "Activo": diccionario_activos[tk],
                "Precio": round(precio, 2),
                "RSI 4H": round(r4, 1),
                "RSI 1D": round(r1, 1),
                "RSI 1W": round(rw, 1)
            }

            if (r4 <= 30 and r1 <= 30 and rw <= 30) or (r4 >= 70 and r1 >= 70 and rw >= 70):
                triple_conf.append(fila)
            if r1 <= 30 or r1 >= 70:
                ext_1d.append(fila)
            if rw <= 30 or rw >= 70:
                ext_1w.append(fila)

            prog2.progress((i + 1) / max(len(sub2), 1))
        prog2.empty()

        st.session_state["m2_triple"] = pd.DataFrame(triple_conf)
        st.session_state["m2_1d"] = pd.DataFrame(ext_1d)
        st.session_state["m2_1w"] = pd.DataFrame(ext_1w)

    if "m2_1d" in st.session_state:
        st.markdown("### 🔥 Triple Confluencia (4H + 1D + 1W)")
        st.dataframe(st.session_state["m2_triple"], use_container_width=True)

        st.markdown("### 📅 Extremos en Gráfico Diario (1D)")
        st.dataframe(st.session_state["m2_1d"], use_container_width=True)

        st.markdown("### 🗓️ Extremos en Gráfico Semanal (1W)")
        st.dataframe(st.session_state["m2_1w"], use_container_width=True)

        frames_m2 = [st.session_state["m2_triple"], st.session_state["m2_1d"], st.session_state["m2_1w"]]
        no_vacios = [f for f in frames_m2 if not f.empty]
        todos_m2 = pd.concat(no_vacios).drop_duplicates(subset=["Símbolo"]) if no_vacios else pd.DataFrame()
        if not todos_m2.empty:
            sel_m2 = st.selectbox("Ver gráfico de activo detectado:", todos_m2["Símbolo"].tolist())
            if sel_m2:
                mostrar_grafico_institucional(sel_m2, diccionario_activos[sel_m2], intervalo="1d")

# =========================================================================
# MÓDULO 3: CONFLUENCIA MULTITEMPORAL & GRÁFICO PRO
# =========================================================================
elif modulo == "3. 🎯 Confluencia Multitemporal & Gráfico Pro":
    st.subheader("🎯 Confluencia Multitemporal (1H, 4H, 1D y 1W)")
    col_3a, col_3b = st.columns(2)
    with col_3a:
        seg_m3 = st.selectbox("Segmento:", ["Todo (Top 10 Cripto + Bolsa EE. UU.)", "Solo Bolsa EE. UU.", "Solo Top 10 Criptomonedas"], index=0, key="seg_m3")
    with col_3b:
        limite_m3 = st.slider("Activos a analizar:", 10, len(lista_tickers), min(100, len(lista_tickers)), key="lim_m3")

    base_m3 = lista_bolsa_300 if seg_m3 == "Solo Bolsa EE. UU." else (lista_top10_criptos if seg_m3 == "Solo Top 10 Criptomonedas" else lista_tickers)

    if st.button("🎯 Buscar Confluencias Activas"):
        conf_rows = []
        prog3 = st.progress(0)
        sub3 = base_m3[:limite_m3]

        for i, tk in enumerate(sub3):
            senales_activas = []
            for tf_k in ["1h", "4h", "1d", "1w"]:
                d_ind = calcular_indicadores(descargar_datos(tk, tf_k, "3mo"))
                _, _, sen = detectar_divergencias(d_ind)
                if sen != "NEUTRAL":
                    senales_activas.append(f"{tf_k.upper()}: {sen}")

            if len(senales_activas) >= 2:
                conf_rows.append({
                    "Símbolo": tk,
                    "Activo": diccionario_activos[tk],
                    "Total Confluencias": len(senales_activas),
                    "Detalle": " | ".join(senales_activas)
                })
            prog3.progress((i + 1) / max(len(sub3), 1))
        prog3.empty()
        st.session_state["df_m3"] = pd.DataFrame(conf_rows)

    if "df_m3" in st.session_state and not st.session_state["df_m3"].empty:
        st.dataframe(st.session_state["df_m3"], use_container_width=True)
        col_a, col_b = st.columns(2)
        with col_a:
            sel_m3 = st.selectbox("Activo con confluencia:", st.session_state["df_m3"]["Símbolo"].tolist())
        with col_b:
            tf_ver_m3 = st.selectbox("Temporalidad del gráfico:", ["1h", "4h", "1d", "1w"], index=2)
        if sel_m3:
            mostrar_grafico_institucional(sel_m3, diccionario_activos[sel_m3], intervalo=tf_ver_m3)

# =========================================================================
# MÓDULO 4: TERMÓMETRO DE SENTIMIENTO (CNN + CRIPTO + PRESIÓN DEL MOMENTO)
# =========================================================================
elif modulo == "4. 🌡️ Termómetro de Sentimiento (CNN & Cripto)":
    st.subheader("🌡️ Termómetro de Sentimiento: Bolsa (CNN) & Cripto (Alternative.me)")

    st.markdown("### 🇺🇸 CNN Business Fear & Greed Index (cnn.com/markets/fear-and-greed)")
    if not cnn_info["ok"] or cnn_info["score"] is None:
        st.error("No se pudo obtener la lectura en vivo desde el endpoint oficial de CNN (`production.dataviz.cnn.io`).")
    else:
        score_now = cnn_info["score"]
        fig_gauge_cnn = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=score_now,
            delta={"reference": cnn_info["previous_close"] if cnn_info["previous_close"] is not None else score_now},
            title={"text": f"CNN Fear & Greed — {cnn_info['rating']}"},
            gauge={
                "axis": {"range": [0, 100], "tickwidth": 1},
                "bar": {"color": "#ffffff"},
                "steps": [
                    {"range": [0, 25], "color": "#b71c1c"},
                    {"range": [25, 45], "color": "#e65100"},
                    {"range": [45, 55], "color": "#616161"},
                    {"range": [55, 75], "color": "#2e7d32"},
                    {"range": [75, 100], "color": "#00c853"},
                ],
            }
        ))
        fig_gauge_cnn.update_layout(height=320, template="plotly_dark", margin=dict(l=20, r=20, t=50, b=20))
        st.plotly_chart(fig_gauge_cnn, use_container_width=True)

        m_c1, m_c2, m_c3, m_c4, m_c5 = st.columns(5)
        m_c1.metric("Actual", f"{score_now}", cnn_info["rating"])
        m_c2.metric("Cierre Anterior", f"{cnn_info['previous_close']}" if cnn_info["previous_close"] is not None else "N/D")
        m_c3.metric("Hace 1 Semana", f"{cnn_info['one_week_ago']}" if cnn_info["one_week_ago"] is not None else "N/D")
        m_c4.metric("Hace 1 Mes", f"{cnn_info['one_month_ago']}" if cnn_info["one_month_ago"] is not None else "N/D")
        m_c5.metric("Hace 1 Año", f"{cnn_info['one_year_ago']}" if cnn_info["one_year_ago"] is not None else "N/D")

        if cnn_info["componentes"]:
            st.markdown("#### 🧩 Los 7 Indicadores que Componen el Índice CNN")
            st.dataframe(pd.DataFrame(cnn_info["componentes"]), use_container_width=True)

        df_h_cnn = cnn_info["historico_df"]
        if df_h_cnn is not None and not df_h_cnn.empty:
            st.markdown("#### 📈 Serie Histórica Oficial de CNN Fear & Greed")
            rango_cnn = st.selectbox("Ventana histórica CNN:", ["3 Meses", "6 Meses", "1 Año", "Todo el Histórico"], index=1, key="rango_cnn")
            ult_cnn = df_h_cnn["Fecha"].max()
            if rango_cnn == "3 Meses":
                df_p_cnn = df_h_cnn[df_h_cnn["Fecha"] >= ult_cnn - pd.Timedelta(days=90)]
            elif rango_cnn == "6 Meses":
                df_p_cnn = df_h_cnn[df_h_cnn["Fecha"] >= ult_cnn - pd.Timedelta(days=180)]
            elif rango_cnn == "1 Año":
                df_p_cnn = df_h_cnn[df_h_cnn["Fecha"] >= ult_cnn - pd.Timedelta(days=365)]
            else:
                df_p_cnn = df_h_cnn

            fig_h_cnn = go.Figure()
            fig_h_cnn.add_trace(go.Scatter(x=df_p_cnn["Fecha"], y=df_p_cnn["Score"], mode="lines", name="CNN Fear & Greed", line=dict(color="#00f2fe", width=2)))
            fig_h_cnn.add_hline(y=75, line_dash="dash", line_color="#00e676", annotation_text="Extreme Greed (75)")
            fig_h_cnn.add_hline(y=55, line_dash="dot", line_color="#81c784", annotation_text="Greed (55)")
            fig_h_cnn.add_hline(y=45, line_dash="dot", line_color="#ffb74d", annotation_text="Fear (45)")
            fig_h_cnn.add_hline(y=25, line_dash="dash", line_color="#ff5252", annotation_text="Extreme Fear (25)")
            fig_h_cnn.update_layout(height=380, template="plotly_dark", yaxis=dict(range=[0, 100], title="Puntaje (0-100)"), margin=dict(l=20, r=20, t=30, b=20))
            st.plotly_chart(fig_h_cnn, use_container_width=True)

    st.markdown("---")

    st.markdown("### 🪙 Crypto Fear & Greed Index (api.alternative.me)")
    if not cripto_info["ok"] or cripto_info["score"] is None:
        st.error("No se pudo obtener el índice Cripto desde Alternative.me en este momento.")
    else:
        c_now = cripto_info["score"]
        fig_gauge_cr = go.Figure(go.Indicator(
            mode="gauge+number+delta",
            value=c_now,
            delta={"reference": cripto_info["prev_val"] if cripto_info["prev_val"] is not None else c_now},
            title={"text": f"Crypto Fear & Greed — {cripto_info['rating']}"},
            gauge={
                "axis": {"range": [0, 100], "tickwidth": 1},
                "bar": {"color": "#ffffff"},
                "steps": [
                    {"range": [0, 25], "color": "#b71c1c"},
                    {"range": [25, 45], "color": "#e65100"},
                    {"range": [45, 55], "color": "#616161"},
                    {"range": [55, 75], "color": "#2e7d32"},
                    {"range": [75, 100], "color": "#00c853"},
                ],
            }
        ))
        fig_gauge_cr.update_layout(height=320, template="plotly_dark", margin=dict(l=20, r=20, t=50, b=20))
        st.plotly_chart(fig_gauge_cr, use_container_width=True)

        cr1, cr2, cr3, cr4 = st.columns(4)
        cr1.metric("Actual", f"{c_now}", cripto_info["rating"])
        cr2.metric("Lectura Anterior", f"{cripto_info['prev_val']}" if cripto_info["prev_val"] is not None else "N/D")
        cr3.metric("Hace 7 Días", f"{cripto_info['week_val']}" if cripto_info["week_val"] is not None else "N/D")
        cr4.metric("Hace ~30 Días", f"{cripto_info['month_val']}" if cripto_info["month_val"] is not None else "N/D")

        df_h_cr = cripto_info["historico_df"]
        if df_h_cr is not None and not df_h_cr.empty:
            st.markdown("#### 📊 Evolución Reciente Cripto Fear & Greed (Barras del Momento)")
            colores_bar_cr = [
                "#00e676" if v >= 55 else ("#ff5252" if v <= 25 else ("#ffb74d" if v < 45 else "#90a4ae"))
                for v in df_h_cr["Score"]
            ]
            fig_bar_cr = go.Figure()
            fig_bar_cr.add_trace(go.Bar(
                x=df_h_cr["Fecha"].dt.strftime("%Y-%m-%d"),
                y=df_h_cr["Score"],
                marker_color=colores_bar_cr,
                name="Crypto F&G"
            ))
            fig_bar_cr.add_hline(y=75, line_dash="dash", line_color="#00e676")
            fig_bar_cr.add_hline(y=25, line_dash="dash", line_color="#ff5252")
            fig_bar_cr.update_layout(height=360, template="plotly_dark", yaxis=dict(range=[0, 100], title="Puntaje (0-100)"), xaxis=dict(title="Fecha"), margin=dict(l=20, r=20, t=30, b=20))
            st.plotly_chart(fig_bar_cr, use_container_width=True)

    st.markdown("---")

    st.markdown("### ⚖️ Presión Compradores vs. Vendedores (Datos Reales del Momento)")
    flujo_data = obtener_flujo_compradores_vendedores_real()

    if flujo_data["ok"] and flujo_data["long_pct"] is not None and flujo_data["short_pct"] is not None:
        st.caption(f"Fuente de posicionamiento: {flujo_data['fuente_ls']} | Ratio Long/Short: {flujo_data['ls_ratio']}")
        fig_ls = go.Figure()
        fig_ls.add_trace(go.Bar(
            y=["Posiciones (1H)"],
            x=[flujo_data["long_pct"]],
            name=f"Compradores / Long ({flujo_data['long_pct']}%)",
            orientation="h",
            marker_color="#00e676"
        ))
        fig_ls.add_trace(go.Bar(
            y=["Posiciones (1H)"],
            x=[flujo_data["short_pct"]],
            name=f"Vendedores / Short ({flujo_data['short_pct']}%)",
            orientation="h",
            marker_color="#ff5252"
        ))
        fig_ls.update_layout(
            barmode="stack",
            height=170,
            template="plotly_dark",
            xaxis=dict(range=[0, 100], title="Porcentaje (%)"),
            margin=dict(l=20, r=20, t=20, b=30)
        )
        st.plotly_chart(fig_ls, use_container_width=True)
    else:
        st.info("El feed externo de ratio Long/Short no devolvió lectura en este momento; se muestra el balance real de velas alcistas vs. bajistas y volumen de `yfinance` (último mes).")

    if flujo_data["muestra_velas"]:
        df_flujo = pd.DataFrame(flujo_data["muestra_velas"])
        st.dataframe(df_flujo, use_container_width=True)

        activos_lbl = df_flujo["Activo"].tolist()
        alc_vals = [float(str(x).split("%")[0]) for x in df_flujo["Velas Alcistas (1M)"]]
        baj_vals = [float(str(x).split("%")[0]) for x in df_flujo["Velas Bajistas (1M)"]]

        fig_cv = go.Figure()
        fig_cv.add_trace(go.Bar(name="% Velas Alcistas (Cierre > Apertura)", x=activos_lbl, y=alc_vals, marker_color="#00e676"))
        fig_cv.add_trace(go.Bar(name="% Velas Bajistas (Cierre < Apertura)", x=activos_lbl, y=baj_vals, marker_color="#ff5252"))
        fig_cv.update_layout(barmode="group", height=340, template="plotly_dark", yaxis=dict(range=[0, 100], title="% de Velas (1M)"), margin=dict(l=20, r=20, t=30, b=20))
        st.plotly_chart(fig_cv, use_container_width=True)

# =========================================================================
# MÓDULO 5: BÚSQUEDA DE ACTIVO INDIVIDUAL
# =========================================================================
elif modulo == "5. 🔎 Búsqueda de Activo Individual":
    st.subheader("🔎 Análisis Profundo de Activo Individual")
    col_s1, col_s2 = st.columns([2, 1])
    with col_s1:
        ticker_input = st.text_input("Escribe el Ticker (ej. NVDA, SPY, QQQ, IWM, GLD, SLV, GC=F, BTC-USD):", value="NVDA").strip().upper()
    with col_s2:
        tf_m5 = st.selectbox("Temporalidad Gráfico:", ["1h", "4h", "1d", "1w"], index=2)

    if ticker_input:
        tk_obj = yf.Ticker(ticker_input)
        try:
            info = tk_obj.info
        except Exception:
            info = {}

        nombre_ind = info.get("shortName", diccionario_activos.get(ticker_input, ticker_input))
        precio_ind = info.get("currentPrice", info.get("regularMarketPrice", 0))
        mcap = info.get("marketCap", 0)

        m1, m2, m3 = st.columns(3)
        m1.metric("Activo", nombre_ind)
        m2.metric("Precio Actual", f"${precio_ind:,.2f}" if precio_ind else "N/D")
        m3.metric("Capitalización", f"${mcap:,.0f}" if mcap else "N/D")

        filas_tf = []
        for tf_item in ["1h", "4h", "1d", "1w"]:
            d_tmp = calcular_indicadores(descargar_datos(ticker_input, tf_item, "3mo"))
            if d_tmp is not None and not d_tmp.empty:
                r_tmp = extraer_valor_seguro(d_tmp["RSI"])
                dv, tv, sn = detectar_divergencias(d_tmp)
                filas_tf.append({
                    "Temporalidad": tf_item.upper(),
                    "RSI (14)": round(r_tmp, 2),
                    "Divergencia": dv,
                    "Trivergencia": tv,
                    "Señal": sn
                })
        if filas_tf:
            st.dataframe(pd.DataFrame(filas_tf), use_container_width=True)

        mostrar_grafico_institucional(ticker_input, nombre_ind, intervalo=tf_m5)

        if info.get("longBusinessSummary"):
            with st.expander("📄 Perfil y Resumen del Negocio"):
                st.write(info["longBusinessSummary"])

# =========================================================================
# MÓDULO 6: ESCÁNER PRÁCTICO DE OPCIONES (ACCIONES & ETFs EN 4H, 1D Y 1W)
# =========================================================================
elif modulo == "6. 📈 Opciones & Flujo Institucional (Smart Money)":
    st.subheader("📈 Escáner Práctico de Opciones: Acciones y ETFs (4H, 1D y 1W)")
    st.write("Detecta acciones y ETFs de la bolsa EE. UU. en **Sobreventa (RSI ≤ umbral)** o **Sobrecompra (RSI ≥ umbral alto)** en **4H, Diario (1D) y Semanal (1W)** con cadena real de opciones cuando está disponible.")

    col_f1, col_f2, col_f3 = st.columns(3)
    with col_f1:
        tipo_filtro_opt = st.selectbox(
            "Universo de Activos:",
            ["Solo Acciones y ETFs (Recomendado)", "Solo Acciones", "Solo ETFs", "Todos (Top 10 Cripto + Bolsa)"],
            index=0
        )
    with col_f2:
        tf_filtro_opt = st.selectbox(
            "Mostrar señales presentes en:",
            ["Cualquier TF (4H / 1D / 1W)", "Gráfico 4H", "Gráfico Diario (1D)", "Gráfico Semanal (1W)", "Confluencia (2+ TFs)"],
            index=0
        )
    with col_f3:
        umbral_rsi_opt = st.slider("Umbral RSI Sobreventa (≤):", min_value=20, max_value=40, value=30, step=1)
        umbral_rsi_alto = 100 - umbral_rsi_opt

    etfs_conocidos = {
        "SPY", "QQQ", "IWM", "DIA", "GLD", "SLV", "TLT", "IEF", "HYG", "LQD",
        "EEM", "EFA", "XLF", "XLK", "XLE", "XLV", "XLI", "XLY", "XLP", "XLU",
        "XLB", "XLRE", "XLC", "SMH", "SOXX", "XBI", "KRE", "GDX", "GDXJ",
        "USO", "UNG", "ARKK", "IBIT"
    }

    def es_candidato_opciones(ticker_sym, modo_filtro):
        es_cripto = ticker_sym in lista_top10_criptos or ticker_sym.endswith("-USD")
        es_futuro = ticker_sym.endswith("=F")
        es_indice = ticker_sym.startswith("^")
        es_etf = ticker_sym in etfs_conocidos
        es_accion = not (es_cripto or es_futuro or es_indice or es_etf)

        if modo_filtro == "Solo Acciones y ETFs (Recomendado)":
            return es_accion or es_etf
        if modo_filtro == "Solo Acciones":
            return es_accion
        if modo_filtro == "Solo ETFs":
            return es_etf
        return True

    def obtener_cadena_opciones_real(ticker_sym, spot_price):
        strike_call_corto = round(spot_price * 1.02, 2)
        strike_put_corto = round(spot_price * 0.98, 2)
        strike_call_med = round(spot_price * 1.05, 2)
        strike_put_med = round(spot_price * 0.95, 2)

        info_corto = {"strike_c": strike_call_corto, "oi_c": "N/D", "strike_p": strike_put_corto, "oi_p": "N/D", "exp": "0-65 DTE", "real": False}
        info_med = {"strike_c": strike_call_med, "oi_c": "N/D", "strike_p": strike_put_med, "oi_p": "N/D", "exp": "66-240 DTE", "real": False}

        try:
            tk_obj = yf.Ticker(ticker_sym)
            expiraciones = tk_obj.options
            if not expiraciones or len(expiraciones) == 0:
                return info_corto, info_med

            fechas_dt = pd.to_datetime(expiraciones, errors="coerce")
            hoy = pd.Timestamp.now().normalize()
            dtes = (fechas_dt - hoy).days

            idx_corto = [i for i, d in enumerate(dtes) if pd.notna(d) and 1 <= d <= 65]
            exp_corto = expiraciones[idx_corto[-1]] if idx_corto else expiraciones[0]

            idx_med = [i for i, d in enumerate(dtes) if pd.notna(d) and 66 <= d <= 240]
            exp_med = expiraciones[idx_med[len(idx_med) // 2]] if idx_med else expiraciones[-1]

            def extraer_tramo(fecha_exp, etiqueta_exp):
                cadena = tk_obj.option_chain(fecha_exp)
                calls = cadena.calls
                puts = cadena.puts
                if calls is None or calls.empty or puts is None or puts.empty:
                    return {"strike_c": round(spot_price * 1.02, 2), "oi_c": "N/D", "strike_p": round(spot_price * 0.98, 2), "oi_p": "N/D", "exp": fecha_exp, "real": False}

                calls_otm = calls[calls["strike"] >= spot_price]
                puts_otm = puts[puts["strike"] <= spot_price]

                fila_c = calls_otm.iloc[0] if not calls_otm.empty else calls.iloc[(calls["strike"] - spot_price).abs().argsort().iloc[0]]
                fila_p = puts_otm.iloc[-1] if not puts_otm.empty else puts.iloc[(puts["strike"] - spot_price).abs().argsort().iloc[0]]

                oi_c_val = fila_c.get("openInterest", np.nan)
                oi_p_val = fila_p.get("openInterest", np.nan)

                oi_c_str = f"{int(oi_c_val):,}" if pd.notna(oi_c_val) else "0"
                oi_p_str = f"{int(oi_p_val):,}" if pd.notna(oi_p_val) else "0"

                return {
                    "strike_c": round(float(fila_c["strike"]), 2),
                    "oi_c": oi_c_str,
                    "strike_p": round(float(fila_p["strike"]), 2),
                    "oi_p": oi_p_str,
                    "exp": f"{fecha_exp} ({etiqueta_exp})",
                    "real": True
                }

            info_corto = extraer_tramo(exp_corto, "Corto Plazo")
            info_med = extraer_tramo(exp_med, "Mediano Plazo")
        except Exception:
            pass

        return info_corto, info_med

    if st.button("🚀 Ejecutar Escáner de Opciones (4H, 1D y 1W)"):
        base_opt_tickers = lista_top10_criptos + lista_bolsa_300
        candidatos = [t for t in base_opt_tickers if es_candidato_opciones(t, tipo_filtro_opt)]
        filas_corto = []
        filas_mediano = []

        barra_opt = st.progress(0)
        total_cand = max(len(candidatos), 1)

        for idx, ticker_sym in enumerate(candidatos):
            nombre_act = diccionario_activos[ticker_sym]
            df_4h = descargar_datos(ticker_sym, intervalo="4h", periodo="1mo")
            df_1d = descargar_datos(ticker_sym, intervalo="1d", periodo="3mo")
            df_1w = descargar_datos(ticker_sym, intervalo="1w", periodo="1y")

            ind_4h = calcular_indicadores(df_4h)
            ind_1d = calcular_indicadores(df_1d)
            ind_1w = calcular_indicadores(df_1w)

            rsi_4h = extraer_valor_seguro(ind_4h["RSI"]) if ind_4h is not None else None
            rsi_1d = extraer_valor_seguro(ind_1d["RSI"]) if ind_1d is not None else None
            rsi_1w = extraer_valor_seguro(ind_1w["RSI"]) if ind_1w is not None else None

            spot_act = 0.0
            if df_1d is not None and not df_1d.empty:
                spot_act = extraer_valor_seguro(limpiar_serie(df_1d["Close"]))
            elif df_4h is not None and not df_4h.empty:
                spot_act = extraer_valor_seguro(limpiar_serie(df_4h["Close"]))

            tfs_extremos = []
            for label_tf, r_val in [("4H", rsi_4h), ("1D", rsi_1d), ("1W", rsi_1w)]:
                if r_val is not None and r_val > 0:
                    if r_val <= umbral_rsi_opt:
                        tfs_extremos.append(f"{label_tf}: Sobreventa ({r_val:.1f})")
                    elif r_val >= umbral_rsi_alto:
                        tfs_extremos.append(f"{label_tf}: Sobrecompra ({r_val:.1f})")

            cumple_filtro_tf = False
            if tfs_extremos and spot_act > 0:
                unido = " | ".join(tfs_extremos)
                if tf_filtro_opt == "Cualquier TF (4H / 1D / 1W)":
                    cumple_filtro_tf = True
                elif tf_filtro_opt == "Gráfico 4H":
                    cumple_filtro_tf = "4H:" in unido
                elif tf_filtro_opt == "Gráfico Diario (1D)":
                    cumple_filtro_tf = "1D:" in unido
                elif tf_filtro_opt == "Gráfico Semanal (1W)":
                    cumple_filtro_tf = "1W:" in unido
                elif tf_filtro_opt == "Confluencia (2+ TFs)":
                    cumple_filtro_tf = len(tfs_extremos) >= 2

            if cumple_filtro_tf:
                hay_sobreventa = any("Sobreventa" in x for x in tfs_extremos)
                sesgo_txt = "🟢 CALL (Rebote / Sobreventa)" if hay_sobreventa else "🔴 PUT (Retroceso / Sobrecompra)"

                cad_corto, cad_med = obtener_cadena_opciones_real(ticker_sym, spot_act)

                r4_str = f"{rsi_4h:.1f}" if (rsi_4h is not None and rsi_4h > 0) else "N/D"
                r1_str = f"{rsi_1d:.1f}" if (rsi_1d is not None and rsi_1d > 0) else "N/D"
                rw_str = f"{rsi_1w:.1f}" if (rsi_1w is not None and rsi_1w > 0) else "N/D"

                base_row = {
                    "Símbolo": ticker_sym,
                    "Activo": nombre_act,
                    "Spot": f"${spot_act:,.2f}",
                    "RSI 4H": r4_str,
                    "RSI 1D": r1_str,
                    "RSI 1W": rw_str,
                    "TFs en Extremo": " | ".join(tfs_extremos),
                    "Sesgo": sesgo_txt
                }

                filas_corto.append({
                    **base_row,
                    "Vencimiento": cad_corto["exp"],
                    "Call Cercano": f"${cad_corto['strike_c']:,.2f}",
                    "OI Call": cad_corto["oi_c"],
                    "Put Cercano": f"${cad_corto['strike_p']:,.2f}",
                    "OI Put": cad_corto["oi_p"],
                    "Fuente Opciones": "Cadena Real" if cad_corto["real"] else "Estimación Spot"
                })

                filas_mediano.append({
                    **base_row,
                    "Vencimiento": cad_med["exp"],
                    "Call Cercano": f"${cad_med['strike_c']:,.2f}",
                    "OI Call": cad_med["oi_c"],
                    "Put Cercano": f"${cad_med['strike_p']:,.2f}",
                    "OI Put": cad_med["oi_p"],
                    "Fuente Opciones": "Cadena Real" if cad_med["real"] else "Estimación Spot"
                })

            barra_opt.progress((idx + 1) / total_cand)

        barra_opt.empty()
        st.session_state["df_opt_corto_m6"] = pd.DataFrame(filas_corto) if filas_corto else pd.DataFrame()
        st.session_state["df_opt_med_m6"] = pd.DataFrame(filas_mediano) if filas_mediano else pd.DataFrame()
        st.success(f"Escaneo completado sobre {len(candidatos)} activos ({tipo_filtro_opt}).")

    if "df_opt_corto_m6" in st.session_state and not st.session_state["df_opt_corto_m6"].empty:
        st.markdown("### ⚡ Opciones Corto Plazo (0–65 DTE)")
        st.dataframe(st.session_state["df_opt_corto_m6"], use_container_width=True)

        st.markdown("### 📊 Opciones Mediano Plazo (66–240 DTE)")
        st.dataframe(st.session_state["df_opt_med_m6"], use_container_width=True)

        col_g1, col_g2 = st.columns(2)
        with col_g1:
            tickers_opt_disp = st.session_state["df_opt_corto_m6"]["Símbolo"].tolist()
            sel_ticker_m6 = st.selectbox("Ver gráfico técnico del activo detectado:", tickers_opt_disp, key="sel_m6_graf")
        with col_g2:
            tf_graf_m6 = st.selectbox("Temporalidad a visualizar:", ["4h", "1d", "1w"], index=1, key="tf_m6_graf")

        if sel_ticker_m6:
            mostrar_grafico_institucional(sel_ticker_m6, diccionario_activos.get(sel_ticker_m6, sel_ticker_m6), intervalo=tf_graf_m6)
    elif "df_opt_corto_m6" in st.session_state:
        st.info("No se encontraron acciones/ETFs en extremos con los filtros actuales. Prueba ajustar el umbral de RSI.")
    else:
        st.info("Configura los filtros arriba y haz clic en **Ejecutar Escáner de Opciones (4H, 1D y 1W)**.")

# =========================================================================
# MÓDULO 7: DETECCIÓN DE ACTIVOS - ATENCIÓN URGENTE (MA 20, 40, 100 Y 200)
# =========================================================================
elif modulo == "7. 🚨 Detección de Activos - Atención Urgente":
    st.subheader("🚨 Detección de Activos - Atención Urgente (MA 20, 40, 100 y 200)")
    st.write("Detecta activos de entre los **500 principales de la bolsa EE. UU.** (acciones, ETFs, índices y futuros clave) en **Diario (1D) y Semanal (1W)** que se acercan a sus **Medias Móviles Simples MA 100 y/o MA 200**, separando **Gráficos Alcistas** (retrocesos a soporte) y **Gráficos Bajistas** (rebotes a resistencia).")

    col_u1, col_u2, col_u3, col_u4 = st.columns(4)
    with col_u1:
        tf_urgente = st.selectbox(
            "Temporalidad a escanear:",
            ["Ambas (Diario 1D y Semanal 1W)", "Solo Diario (1D)", "Solo Semanal (1W)"],
            index=0
        )
    with col_u2:
        margen_1d = st.slider("Cercanía máxima en 1D (%):", min_value=0.5, max_value=6.0, value=2.5, step=0.5)
    with col_u3:
        margen_1w = st.slider("Cercanía máxima en 1W (%):", min_value=1.0, max_value=10.0, value=4.0, step=0.5)
    with col_u4:
        limite_m7 = st.slider("Cantidad de activos Top Bolsa:", 50, len(lista_bolsa_500), min(300, len(lista_bolsa_500)))

    def evaluar_ma_urgente(df_ind, tf_label, tol_pct):
        """Evalúa cercanía a MA 100 / MA 200 usando exclusivamente Medias Móviles Simples (MA 20, 40, 100, 200)."""
        if df_ind is None or len(df_ind) < 205:
            return None

        close_s = limpiar_serie(df_ind["Close"])
        ma20_s = limpiar_serie(df_ind["MA_20"])
        ma40_s = limpiar_serie(df_ind["MA_40"])
        ma100_s = limpiar_serie(df_ind["MA_100"])
        ma200_s = limpiar_serie(df_ind["MA_200"])
        rsi_s = limpiar_serie(df_ind["RSI"])

        precio = float(close_s.iloc[-1])
        ma20 = float(ma20_s.iloc[-1])
        ma40 = float(ma40_s.iloc[-1])
        ma100 = float(ma100_s.iloc[-1])
        ma200 = float(ma200_s.iloc[-1])
        ma200_prev = float(ma200_s.iloc[-5])
        rsi_val = float(rsi_s.iloc[-1])

        if any(np.isnan(x) or x <= 0 for x in [precio, ma20, ma40, ma100, ma200, ma200_prev]):
            return None

        dist_100 = ((precio - ma100) / ma100) * 100.0
        dist_200 = ((precio - ma200) / ma200) * 100.0

        cerca_100 = abs(dist_100) <= tol_pct
        cerca_200 = abs(dist_200) <= tol_pct

        if not (cerca_100 or cerca_200):
            return None

        zonas = []
        if cerca_100:
            zonas.append(f"MA 100 ({dist_100:+.2f}%)")
        if cerca_200:
            zonas.append(f"MA 200 ({dist_200:+.2f}%)")

        # Lectura de estructura con MA 20, 40, 100 y 200
        pendiente_200_alcista = ma200 >= ma200_prev
        estructura_alcista = (ma100 > ma200 and pendiente_200_alcista and precio >= ma200 * (1 - tol_pct / 100.0))
        estructura_bajista = (ma100 < ma200 and not pendiente_200_alcista and precio <= ma200 * (1 + tol_pct / 100.0))

        # Posición de MA 20 y MA 40 como contexto de impulso
        if ma20 > ma40 > ma100:
            alineacion_ma = "MA20 > MA40 > MA100 (Impulso Alcista)"
        elif ma20 < ma40 < ma100:
            alineacion_ma = "MA20 < MA40 < MA100 (Impulso Bajista)"
        else:
            alineacion_ma = f"MA20: {ma20:,.2f} | MA40: {ma40:,.2f}"

        if estructura_alcista:
            return {
                "regimen": "ALCISTA",
                "Temporalidad": tf_label,
                "Precio": round(precio, 2),
                "MA 20": round(ma20, 2),
                "MA 40": round(ma40, 2),
                "MA 100": round(ma100, 2),
                "MA 200": round(ma200, 2),
                "Zona en Prueba": " | ".join(zonas),
                "Contexto MA": alineacion_ma,
                "RSI (14)": round(rsi_val, 1),
                "Alerta": "🟢 Retroceso Alcista en Soporte MA"
            }
        elif estructura_bajista:
            return {
                "regimen": "BAJISTA",
                "Temporalidad": tf_label,
                "Precio": round(precio, 2),
                "MA 20": round(ma20, 2),
                "MA 40": round(ma40, 2),
                "MA 100": round(ma100, 2),
                "MA 200": round(ma200, 2),
                "Zona en Prueba": " | ".join(zonas),
                "Contexto MA": alineacion_ma,
                "RSI (14)": round(rsi_val, 1),
                "Alerta": "🔴 Rebote Bajista en Resistencia MA"
            }
        return None

    if st.button("🚨 Escanear Atención Urgente (MA 20 / 40 / 100 / 200)"):
        alcistas_urg = []
        bajistas_urg = []

        sub_m7 = lista_bolsa_500[:limite_m7]
        prog7 = st.progress(0)
        total_m7 = max(len(sub_m7), 1)

        escanear_1d = tf_urgente in ["Ambas (Diario 1D y Semanal 1W)", "Solo Diario (1D)"]
        escanear_1w = tf_urgente in ["Ambas (Diario 1D y Semanal 1W)", "Solo Semanal (1W)"]

        for idx, tk in enumerate(sub_m7):
            nombre_tk = diccionario_activos[tk]

            if escanear_1d:
                df_d = descargar_datos(tk, intervalo="1d", periodo="2y")
                ind_d = calcular_indicadores(df_d)
                res_d = evaluar_ma_urgente(ind_d, "1D (Diario)", margen_1d)
                if res_d:
                    fila_d = {"Símbolo": tk, "Activo": nombre_tk, **{k: v for k, v in res_d.items() if k != "regimen"}}
                    if res_d["regimen"] == "ALCISTA":
                        alcistas_urg.append(fila_d)
                    else:
                        bajistas_urg.append(fila_d)

            if escanear_1w:
                df_w = descargar_datos(tk, intervalo="1w", periodo="5y")
                ind_w = calcular_indicadores(df_w)
                res_w = evaluar_ma_urgente(ind_w, "1W (Semanal)", margen_1w)
                if res_w:
                    fila_w = {"Símbolo": tk, "Activo": nombre_tk, **{k: v for k, v in res_w.items() if k != "regimen"}}
                    if res_w["regimen"] == "ALCISTA":
                        alcistas_urg.append(fila_w)
                    else:
                        bajistas_urg.append(fila_w)

            prog7.progress((idx + 1) / total_m7)

        prog7.empty()
        st.session_state["m7_alcistas"] = pd.DataFrame(alcistas_urg) if alcistas_urg else pd.DataFrame()
        st.session_state["m7_bajistas"] = pd.DataFrame(bajistas_urg) if bajistas_urg else pd.DataFrame()
        st.success(f"Escaneo de Atención Urgente completado sobre {len(sub_m7)} activos.")

    if "m7_alcistas" in st.session_state or "m7_bajistas" in st.session_state:
        df_alc_m7 = st.session_state.get("m7_alcistas", pd.DataFrame())
        df_baj_m7 = st.session_state.get("m7_bajistas", pd.DataFrame())

        st.markdown("### 🟢 1. Gráficos Alcistas en Retroceso hacia MA 100 / MA 200 (Oportunidad de Compra / Call)")
        if not df_alc_m7.empty:
            st.dataframe(df_alc_m7, use_container_width=True)
        else:
            st.info("No se detectaron activos alcistas dentro del margen configurado cerca de MA 100 o MA 200.")

        st.markdown("### 🔴 2. Gráficos Bajistas en Rebote hacia Resistencia MA 100 / MA 200 (Oportunidad de Corto / Put)")
        if not df_baj_m7.empty:
            st.dataframe(df_baj_m7, use_container_width=True)
        else:
            st.info("No se detectaron activos bajistas dentro del margen configurado cerca de MA 100 o MA 200.")

        frames_m7 = [f for f in [df_alc_m7, df_baj_m7] if not f.empty]
        if frames_m7:
            todos_m7 = pd.concat(frames_m7).drop_duplicates(subset=["Símbolo"])
            col_g7_1, col_g7_2 = st.columns(2)
            with col_g7_1:
                sel_m7 = st.selectbox("Inspeccionar gráfico con MA 20, 40, 100 y 200:", todos_m7["Símbolo"].tolist(), key="sel_m7_graf")
            with col_g7_2:
                tf_m7_graf = st.selectbox("Temporalidad a visualizar:", ["1d", "1w"], index=0, key="tf_m7_graf")
            if sel_m7:
                mostrar_grafico_ma_urgente(sel_m7, diccionario_activos.get(sel_m7, sel_m7), intervalo=tf_m7_graf)
    else:
        st.info("Ajusta los márgenes de cercanía y haz clic en **🚨 Escanear Atención Urgente (MA 20 / 40 / 100 / 200)**.")
