import json,csv,os
from collections import defaultdict
os.chdir(os.path.expanduser('~/workspace/research/factor-darwin'))
dz=open('data/darwinex_zero_stocks_2026-12-14.txt').read().split()
sec=json.load(open('data/dz_sectors_yahoo.json')); sec['K']={'sector':'Consumer Defensive','industry':'Packaged Foods','name':'Kellanova'}
mapping={'Technology':'Tecnología de la información','Healthcare':'Salud','Financial Services':'Finanzas','Consumer Cyclical':'Consumo discrecional','Consumer Defensive':'Consumo básico','Industrials':'Industriales','Basic Materials':'Materiales','Energy':'Energía','Utilities':'Utilities','Communication Services':'Servicios de comunicación','Real Estate':'Inmobiliario'}
corr=json.load(open('data/gics_corrections.json')); corr['DLB']='Tecnología de la información'; corr.update({'ARMK':'Consumo discrecional','TDY':'Tecnología de la información','GPK':'Materiales'})
IG={
'Software - Application':'Software y servicios','Software - Infrastructure':'Software y servicios','Information Technology Services':'Software y servicios','Internet Content & Information':'Medios y entretenimiento',
'Semiconductors':'Semiconductores y equipos','Semiconductor Equipment & Materials':'Semiconductores y equipos','Solar':'Semiconductores y equipos',
'Communication Equipment':'Hardware y equipos tecnológicos','Computer Hardware':'Hardware y equipos tecnológicos','Consumer Electronics':'Hardware y equipos tecnológicos','Electronic Components':'Hardware y equipos tecnológicos','Electronics & Computer Distribution':'Hardware y equipos tecnológicos','Scientific & Technical Instruments':'Hardware y equipos tecnológicos',
'Utilities - Regulated Electric':'Utilities','Utilities - Regulated Water':'Utilities','Utilities - Regulated Gas':'Utilities','Utilities - Independent Power Producers':'Utilities','Utilities - Diversified':'Utilities',
'Specialty Industrial Machinery':'Bienes de capital','Aerospace & Defense':'Bienes de capital','Building Products & Equipment':'Bienes de capital','Engineering & Construction':'Bienes de capital','Farm & Heavy Construction Machinery':'Bienes de capital','Electrical Equipment & Parts':'Bienes de capital','Tools & Accessories':'Bienes de capital','Conglomerates':'Bienes de capital','Building Materials':'Materiales',
'Specialty Business Services':'Servicios comerciales y profesionales','Consulting Services':'Servicios comerciales y profesionales','Staffing & Employment Services':'Servicios comerciales y profesionales','Waste Management':'Servicios comerciales y profesionales','Pollution & Treatment Controls':'Servicios comerciales y profesionales','Industrial Distribution':'Bienes de capital',
'Airlines':'Transporte','Railroads':'Transporte','Trucking':'Transporte','Integrated Freight & Logistics':'Transporte','Rental & Leasing Services':'Transporte',
'Auto Parts':'Automóviles y componentes','Auto Manufacturers':'Automóviles y componentes',
'Apparel Manufacturing':'Bienes duraderos y confección','Footwear & Accessories':'Bienes duraderos y confección','Furnishings, Fixtures & Appliances':'Bienes duraderos y confección','Recreational Vehicles':'Bienes duraderos y confección','Luxury Goods':'Bienes duraderos y confección','Residential Construction':'Bienes duraderos y confección','Leisure':'Bienes duraderos y confección',
'Resorts & Casinos':'Servicios al consumidor','Restaurants':'Servicios al consumidor','Lodging':'Servicios al consumidor','Travel Services':'Servicios al consumidor','Personal Services':'Servicios al consumidor','Gambling':'Servicios al consumidor',
'Specialty Retail':'Distribución y retail discrecional','Discount Stores':'Distribución y retail discrecional','Internet Retail':'Distribución y retail discrecional','Auto & Truck Dealerships':'Distribución y retail discrecional','Apparel Retail':'Distribución y retail discrecional','Home Improvement Retail':'Distribución y retail discrecional','Department Stores':'Distribución y retail discrecional',
'Grocery Stores':'Distribución y retail básico','Food Distribution':'Distribución y retail básico',
'Packaged Foods':'Alimentación, bebidas y tabaco','Beverages - Non-Alcoholic':'Alimentación, bebidas y tabaco','Beverages - Brewers':'Alimentación, bebidas y tabaco','Tobacco':'Alimentación, bebidas y tabaco','Farm Products':'Alimentación, bebidas y tabaco','Confectioners':'Alimentación, bebidas y tabaco','Agricultural Inputs':'Materiales',
'Household & Personal Products':'Productos del hogar y personales',
'Medical Devices':'Equipos y servicios sanitarios','Medical Instruments & Supplies':'Equipos y servicios sanitarios','Diagnostics & Research':'Farmacéuticas, biotecnología y ciencias de la vida','Healthcare Plans':'Equipos y servicios sanitarios','Medical Care Facilities':'Equipos y servicios sanitarios','Medical Distribution':'Equipos y servicios sanitarios','Health Information Services':'Equipos y servicios sanitarios',
'Biotechnology':'Farmacéuticas, biotecnología y ciencias de la vida','Drug Manufacturers - General':'Farmacéuticas, biotecnología y ciencias de la vida','Drug Manufacturers - Specialty & Generic':'Farmacéuticas, biotecnología y ciencias de la vida',
'Banks - Regional':'Bancos','Banks - Diversified':'Bancos',
'Asset Management':'Servicios financieros','Credit Services':'Servicios financieros','Capital Markets':'Servicios financieros','Financial Data & Stock Exchanges':'Servicios financieros','Financial Conglomerates':'Servicios financieros',
'Insurance - Property & Casualty':'Seguros','Insurance - Life':'Seguros','Insurance Brokers':'Seguros','Insurance - Diversified':'Seguros','Insurance - Specialty':'Seguros','Insurance - Reinsurance':'Seguros',
'Specialty Chemicals':'Materiales','Chemicals':'Materiales','Packaging & Containers':'Materiales','Steel':'Materiales','Gold':'Materiales','Aluminum':'Materiales','Copper':'Materiales',
'Oil & Gas E&P':'Energía','Oil & Gas Equipment & Services':'Energía','Oil & Gas Midstream':'Energía','Oil & Gas Integrated':'Energía','Oil & Gas Refining & Marketing':'Energía',
'Telecom Services':'Servicios de telecomunicaciones',
'Entertainment':'Medios y entretenimiento','Advertising Agencies':'Medios y entretenimiento','Broadcasting':'Medios y entretenimiento','Publishing':'Medios y entretenimiento','Electronic Gaming & Multimedia':'Medios y entretenimiento',
'Real Estate Services':'Gestión y desarrollo inmobiliario','REIT - Specialty':'REITs de renta variable','REIT - Industrial':'REITs de renta variable','REIT - Retail':'REITs de renta variable',
}
EXC={'V':'Servicios financieros','MA':'Servicios financieros','PYPL':'Servicios financieros','GPN':'Servicios financieros','FIS':'Servicios financieros','CPAY':'Servicios financieros','EEFT':'Servicios financieros','JKHY':'Servicios financieros','WEX':'Servicios financieros','XYZ':'Servicios financieros','FDS':'Servicios financieros','ADP':'Servicios comerciales y profesionales','PAYX':'Servicios comerciales y profesionales','PAYC':'Servicios comerciales y profesionales','CTAS':'Servicios comerciales y profesionales','EFX':'Servicios comerciales y profesionales','VRSK':'Servicios comerciales y profesionales','TRU':'Servicios comerciales y profesionales','CPRT':'Servicios comerciales y profesionales','CACI':'Servicios comerciales y profesionales','LDOS':'Servicios comerciales y profesionales','SAIC':'Servicios comerciales y profesionales','BAH':'Servicios comerciales y profesionales','J':'Servicios comerciales y profesionales','UBER':'Transporte','LYFT':'Transporte','ARMK':'Servicios al consumidor','ROL':'Servicios comerciales y profesionales','SITE':'Bienes de capital','BLDR':'Bienes de capital','DLB':'Hardware y equipos tecnológicos','ZBRA':'Hardware y equipos tecnológicos','TDY':'Hardware y equipos tecnológicos','ROP':'Bienes de capital','FTV':'Bienes de capital','CSGP':'Gestión y desarrollo inmobiliario','CBRE':'Gestión y desarrollo inmobiliario','JLL':'Gestión y desarrollo inmobiliario','AMT':'REITs de renta variable','CCI':'REITs de renta variable','PLD':'REITs de renta variable','PSA':'REITs de renta variable','SPG':'REITs de renta variable','CASY':'Distribución y retail básico','AVY':'Materiales','BALL':'Materiales','CCK':'Materiales','IP':'Materiales','PKG':'Materiales','VVV':'Materiales','ENPH':'Semiconductores y equipos','FSLR':'Semiconductores y equipos','GOOG':'Medios y entretenimiento','GOOGL':'Medios y entretenimiento','META':'Medios y entretenimiento','NFLX':'Medios y entretenimiento','TTD':'Medios y entretenimiento','PINS':'Medios y entretenimiento','ZG':'Medios y entretenimiento','ZD':'Medios y entretenimiento','BJ':'Distribución y retail básico','COST':'Distribución y retail básico','DG':'Distribución y retail básico','DLTR':'Distribución y retail básico','OLLI':'Distribución y retail básico','TGT':'Distribución y retail básico','WMT':'Distribución y retail básico','CABO':'Medios y entretenimiento','CHTR':'Medios y entretenimiento','CMCSA':'Medios y entretenimiento','IRDM':'Servicios de telecomunicaciones','VZ':'Servicios de telecomunicaciones','T':'Servicios de telecomunicaciones','TMUS':'Servicios de telecomunicaciones'}
def load(p): return set(x.upper().replace('.','') for x in open(p).read().split())
idx={n:load(f'data/{n}_2026-12-14.txt') for n in ['sp500','sp400','sp600']}
rows=[]
for t in dz:
    s=corr.get(t,mapping[sec[t]['sector']])
    ig=EXC.get(t,IG.get(sec[t].get('industry'),'Sin clasificar'))
    mem=[n.upper() for n,v in idx.items() if t.upper() in v]
    rows.append({'ticker':t,'sector_gics':s,'grupo_industrial_gics':ig,'indice_sp':'+'.join(mem) or 'fuera del S&P 1500','nombre':sec[t].get('name') or ''})
out=os.path.expanduser('~/workspace/your_files/darwinex_zero_gics_nivel2_2026-12-14.csv')
with open(out,'w',newline='') as f:
    w=csv.DictWriter(f,fieldnames=rows[0].keys()); w.writeheader(); w.writerows(rows)
groups=defaultdict(lambda: defaultdict(list))
for r in rows: groups[r['sector_gics']][r['grupo_industrial_gics']].append(r['ticker'])
for s in sorted(groups,key=lambda s:-sum(len(v) for v in groups[s].values())):
    tot=sum(len(v) for v in groups[s].values())
    print(f"\n{s} ({tot})")
    for ig in sorted(groups[s],key=lambda k:-len(groups[s][k])):
        print(f"  {ig} ({len(groups[s][ig])}): {' '.join(groups[s][ig])}")
# Audit corrections 2026-12-14 (applied to CSVs; see audit note in README/data)
AUDIT_CORRECTIONS = {
 'TDY': ('Industriales','Bienes de capital'), 'BR': ('Industriales','Servicios comerciales y profesionales'),
 'SSNC': ('Industriales','Servicios comerciales y profesionales'), 'G': ('Industriales','Servicios comerciales y profesionales'),
 'PAYC': ('Tecnología de la información','Software y servicios'), 'CDW': ('Tecnología de la información','Hardware y equipos tecnológicos'),
 'DLB': ('Tecnología de la información','Software y servicios'), 'PLNT': ('Consumo discrecional','Servicios al consumidor'),
 'TRIP': ('Servicios de comunicación','Medios y entretenimiento'), 'URI': ('Industriales','Bienes de capital'),
 'WAB': ('Industriales','Bienes de capital'), 'PFG': ('Finanzas','Seguros'), 'BNY': ('Finanzas','Servicios financieros'),
 'AAP': ('Consumo discrecional','Distribución y retail discrecional'), 'AZO': ('Consumo discrecional','Distribución y retail discrecional'),
 'GPC': ('Consumo discrecional','Distribución y retail discrecional'), 'LKQ': ('Consumo discrecional','Distribución y retail discrecional'),
 'ORLY': ('Consumo discrecional','Distribución y retail discrecional'),
 'BIO': ('Salud','Farmacéuticas, biotecnología y ciencias de la vida'), 'BRKR': ('Salud','Farmacéuticas, biotecnología y ciencias de la vida'),
}
