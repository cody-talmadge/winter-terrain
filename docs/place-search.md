# Place search

The map uses Stadia Maps Geocoding & Search v2 autocomplete at `https://api.stadiamaps.com/geocoding/v2/autocomplete`. Its result set includes venues/points of interest and named localities. Requests wait 300 ms after typing, require three characters, ask for at most six results, and are cancelled when the query changes. Stadia documents autocomplete v2 at 1 credit per request and lists it on Free, Starter, Standard, and Professional. Free includes 200,000 credits per month for development, evaluation, and non-commercial use; paid plans are required for commercial use. Credit exhaustion returns HTTP 429 unless additional usage is enabled. Temporary in-session result display is permitted on all plans.

## Owner setup

1. In Stadia Maps Client Dashboard, open **Manage Properties** and select the property used by the existing Stadia map style.
2. Add each production site hostname under **Authentication Configuration**. Browser requests use Stadia's domain-based authentication, so no API key or new application secret is needed. Include the actual hostnames used by Cloudflare Pages (including any preview hostname that should be allowed). Localhost works without authentication and may have stricter development limits.
3. Confirm the account's plan is appropriate for the site's commercial status and inspect its shared monthly credit pool in the dashboard. Map tiles and search draw on that pool. The repository does not assume a plan or configure provider account settings.
4. Ensure the deployed site's referrer policy permits the browser to send the origin/referrer headers Stadia uses for domain auth; Stadia recommends a policy such as `strict-origin-when-cross-origin` for HTTPS.

## Search behavior and data

Queries are constrained to the configured Mt. Hood or PNW rectangle and biased toward the live map center. Returned coordinates are checked against the same region bounds before display. Search selection uses MapLibre `flyTo`; the existing `moveend` handler updates the shareable URL. Search does not change the selected snow timeline frame. No search query or selected coordinate is sent to analytics.

Stadia's geocoding/search API documents sources including OpenStreetMap, OpenAddresses, Who's On First, GeoNames, and Foursquare; each response includes source attribution metadata. Result availability depends on provider coverage and data refresh. If field use reveals missing local destinations, maintain a small supplemental file of verified named destinations (name, category, context, coordinates, source URL, attribution/license, and last-checked date). Prefer official Forest Service, state park, ski-area, or local land-manager open data; preserve each source's attribution and license. Review it before each winter season and after source changes. Only add destinations with clear public access context, and keep the list limited to recurring local misses. Search results are temporary UI data; do not persist Stadia results as a cache on the current plan.

## Attribution

Keep the existing Stadia basemap attribution control visible. Stadia's response-format docs state that the attribution link must be included when the app does not already use Stadia Maps and its standard basemap attribution; this map does, and keeps that control present. The search UI labels the provider through this page and does not imply that search names are a substitute for official trail, road, or closure information. Provider-specific attribution and data source terms can change; check the current Stadia [autocomplete docs](https://docs.stadiamaps.com/geocoding-search-autocomplete/autocomplete/), [response/attribution docs](https://docs.stadiamaps.com/geocoding-search-autocomplete/api-response-format/), [authentication docs](https://docs.stadiamaps.com/authentication/), [pricing](https://stadiamaps.com/pricing/), and [service limits](https://docs.stadiamaps.com/limits) during owner setup.
