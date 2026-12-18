"""Reference pages: methodology, sources, about, disclaimer, corrections."""

PAGES = {
    "methodology": ("How the figures are produced", """
<h1>Methodology</h1>
<p>Every figure on this site comes from the Centers for Medicare &amp; Medicaid Services (CMS) Provider Data Catalog. Values are shown exactly as CMS published them. When CMS did not publish a value, the site shows "Not available" with CMS's footnote, and never estimates or back-calculates a figure.</p>
<h2>What the site adds</h2>
<h3 id="texas-median">{state_name} value</h3>
<p>Where CMS publishes a {state_name} figure for a measure, that figure is shown. Where it does not (for example most readmission and death rates, for which CMS publishes only counts of hospitals better or worse than the nation), the site shows the median of the published values of {state_name} hospitals, marked with a small <sup>m</sup>. Suppressed or missing values are left out of the median.</p>
<h3>Ordering on measure pages</h3>
<p>Measure pages list hospitals in order of their published value, most favourable first when CMS defines a direction. Only hospitals with a published numeric value are ordered. Small hospitals often have wide confidence intervals; the interval is shown beside each value where CMS publishes one.</p>
<h3>Comparison wording</h3>
<p>The "CMS comparison" column repeats CMS's own category, such as "No Different Than the National Rate". The site adds no judgements of its own.</p>
<h3>Charts</h3>
<p>On each bar, T marks the {state_name} value and N the national value.</p>
<h3>Plain-English names</h3>
<p>Measure names are rewritten in plain English; the official CMS name and identifier are on each measure page.</p>
<h2 id="finance">Finances</h2>
<p>Financial figures come from each hospital's most recent Medicare cost report in CMS's Hospital Provider Cost Report file. Cost reports are filed by hospitals, are not audited before publication, and cover each hospital's own fiscal year. Where a hospital filed more than one report, the one with the latest fiscal year end is used. The site calculates:</p>
<ul>
<li><strong>Operating margin</strong>: net income from service to patients divided by net patient revenue.</li>
<li><strong>Total margin</strong>: net income divided by net patient revenue plus other income.</li>
<li><strong>Uncompensated care share</strong>: cost of uncompensated care (charity care and bad debt at cost) divided by total costs.</li>
<li><strong>Current ratio</strong>: total current assets divided by total current liabilities.</li>
<li><strong>Bed occupancy</strong>: total inpatient days divided by bed days available.</li>
</ul>
<p>Margins beyond plus or minus 200% are treated as incomplete reports and not shown. Peer groups are based on the number of beds in the cost report: 1 to 25, 26 to 99, 100 to 299, and 300 or more.</p>
<h3 id="flags">Financial indicators</h3>
<p>Hospital pages list these factual indicators when they apply: negative operating margin, negative total margin, current liabilities greater than current assets, and bed occupancy under 20%. They describe a single cost report year and are not a prediction about any hospital.</p>
<p>Peer groups combine bed size with the rural or urban status recorded in the cost report; critical access and rural emergency hospitals without a cost report status are treated as rural.</p>
<h2>Map and distances</h2>
<p>Hospital positions on the map use the centre of the hospital's ZIP code (or county when the ZIP code is not found), so they are approximate. Distances are straight-line miles to the nearest hospital listed by CMS with emergency services; driving distances are longer and free-standing emergency centres are not included. County outlines: U.S. Census Bureau, via us-atlas.</p>
<h2>County context</h2>
<p>County figures come from CMS's Medicare Geographic Variation file and describe people in traditional (fee-for-service) Medicare, with Medicare Advantage participation shown separately.</p>
<h2>Medicare inpatient services</h2>
<p>Discharges and payments by diagnosis-related group come from CMS's Medicare Inpatient Hospitals by Provider and Service file (fee-for-service only). CMS suppresses any hospital and group with fewer than 11 discharges; the site never fills in those gaps.</p>
<h2>Data age</h2>
<p>CMS refreshes hospital data about every quarter, and each measure covers a collection period that is often one to three years before the release. The collection period is shown beside every measure, and every page shows when the data was loaded and the CMS release date.</p>
"""),
    "sources": ("Sources", """
<h1>Sources</h1>
<p>All data comes from public-use files in the <a href="https://data.cms.gov/provider-data/topics/hospitals">CMS Provider Data Catalog</a>, hospital topic, filtered to {state_name} where files are published by hospital or by state:</p>
<ul>{source_list}</ul>
<p>No patient-level, research or limited data sets are used. No CPT or UB-04 codes are displayed.</p>
"""),
    "about": ("About", """
<h1>About {site_name}</h1>
<p>{site_name} turns Medicare's free public hospital data into one readable page per {state_name} hospital. It is an independent publication, not affiliated with or endorsed by CMS, Medicare, HHS or any hospital, and it uses no government logos.</p>
<p>The site sets no cookies, collects no personal data and loads no third-party trackers.</p>
"""),
    "disclaimer": ("Disclaimer", """
<h1>Disclaimer</h1>
<p>This site is information, not medical advice. Figures describe past performance during each measure's collection period and may not reflect current care. Talk to your doctor when choosing a hospital.</p>
<p>The site reproduces CMS public data as published and may contain errors introduced in processing. If you find one, please <a href="/corrections/">report it</a>.</p>
"""),
    "corrections": ("Report a correction", """
<h1>Report a correction</h1>
<p>If a figure on this site does not match CMS's published data, email <a href="mailto:{contact_email}">{contact_email}</a> with the page address and the figure in question. Reported errors are answered within 5 business days.</p>
<p>If you believe CMS's own data is wrong, hospitals can contact CMS through the Hospital Quality Reporting program.</p>
"""),
}
