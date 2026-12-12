# County staff

**Where:** the county service, a separate small program the county runs on its own server: `https://<county server>/`. School hubs never link to it, and it never links back.

**Getting in:** the dashboard password the county's administrator sets (`COUNTY_DASHBOARD_PASSWORD`, at least 16 characters). Without one, the dashboards stay closed.

**What you see:**

- **Low use:** classes where fewer than half the learners practised in their latest week.
- **Schools:** every registered school, its classes, and when it last sent summaries.
- **A school's page:** each class week by week: learners, how many practised, minutes, sessions, skills mastered by 5 or more, pre and post assessment averages, common mistakes. "under 5" is a number left out to protect children's privacy.

**What you never see:** names, nicknames or learner ids. Hubs send only class summaries, encrypted to the county's key and signed by the hub ([Child safety](../CHILD_SAFETY.md#data-and-privacy)).

**For the county's administrator:** making the county's key, registering school hubs, importing USB sticks and running the service are in the [county service README](https://github.com/snipher-marube/arcx/blob/main/county/README.md). Hubs only send anything once the DPIA, ODPC registration and county data agreement are done.
