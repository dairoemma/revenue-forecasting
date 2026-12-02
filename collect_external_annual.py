import pandas as pd
fundamentals_quarterly = pd.read_csv("fundamentals_quarterly.csv")

import requests
import time
from io import BytesIO
from zipfile import ZipFile

headers = {'User-Agent': 'Revenue Research ' + input('Contact email: ')}

# identify software companies from SEC filings
url = 'https://www.sec.gov/files/dera/data/financial-statement-data-sets/2026q1.zip'
response = requests.get(url, headers=headers, timeout=120)
response.raise_for_status()

with ZipFile(BytesIO(response.content)) as archive:
    submissions = pd.read_csv(archive.open('sub.txt'), sep='\t', usecols=['cik', 'sic', 'form'])

original_ciks = set(fundamentals_quarterly['cik'])
ciks = submissions.loc[(submissions['sic'] == 7372) & (submissions['form'] == '10-K'), 'cik'].unique()
ciks = sorted(set(ciks) - original_ciks)

# collect reported annual revenue
tags = ['RevenueFromContractWithCustomerExcludingAssessedTax', 'Revenues', 'SalesRevenueNet', 'RevenueFromContractWithCustomerIncludingAssessedTax']
records = []

for cik in ciks:
    url = f'https://data.sec.gov/api/xbrl/companyfacts/CIK{int(cik):010d}.json'
    response = requests.get(url, headers=headers, timeout=60)
    time.sleep(0.2)

    if response.status_code == 404:
        continue

    response.raise_for_status()
    company = response.json()
    facts = company['facts'].get('us-gaap', {})

    for priority, tag in enumerate(tags):
        for row in facts.get(tag, {}).get('units', {}).get('USD', []):
            if row.get('form') == '10-K' and row.get('fp') == 'FY' and 'start' in row:
                duration = (pd.Timestamp(row['end']) - pd.Timestamp(row['start'])).days
                delay = (pd.Timestamp(row['filed']) - pd.Timestamp(row['end'])).days

                if 335 <= duration <= 395 and 0 <= delay <= 150 and row['filed'] <= '2026-11-30':
                    records.append([cik, company['entityName'], row['fy'], row['val'], row['end'], row['filed'], row['accn'], tag, priority])

external_annual = pd.DataFrame(records, columns=['cik', 'company_name', 'fiscal_year', 'annual_revenue_usd', 'period_end', 'filed', 'accession', 'tag', 'priority'])
external_annual = external_annual[external_annual['fiscal_year'].between(2018, 2026)]
external_annual = external_annual.sort_values(['filed', 'priority']).drop_duplicates(['cik', 'fiscal_year'])
external_annual.drop(columns='priority').to_csv('external_annual.csv', index=False)

print('External companies:', external_annual['cik'].nunique())
print('Annual observations:', len(external_annual))
