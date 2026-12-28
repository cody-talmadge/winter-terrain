import { DEFAULT_REGION } from "../lib/region";

const repo = "https://github.com/cody-talmadge/snow-coverage";
const isPnw = DEFAULT_REGION === "pnw";

export function About() {
  const mapUrlSuffix = window.location.search + window.location.hash;
  return <main className="about-page">
    <header className="site-nav about-site-nav">
      <a className="site-brand" href={`/${mapUrlSuffix}`} aria-label="Winter Terrain map">
        <img src="/favicon.svg" alt="" width="40" height="40" />
        <span>Winter Terrain</span>
      </a>
      <nav className="site-nav-links" aria-label="Main navigation">
        <a className="site-nav-link" href={`/${mapUrlSuffix}`}>Map</a>
        <a className="site-nav-link is-current" href={`/about${mapUrlSuffix}`} aria-current="page">About</a>
      </nav>
    </header>
    <div className="about-content">
      <p className="about-eyebrow">{isPnw ? "Pacific Northwest · Oregon, Washington, and Idaho" : "Mt. Hood · Oregon"}</p>
      <h1>About Winter Terrain</h1>
      <p className="about-lead">Winter Terrain is an experimental way to explore where snow may be lingering or changing. {isPnw ? "The map covers Oregon, Washington, and Idaho." : "The current pilot covers Mt. Hood, Oregon."}</p>
      <section>
        <h2>Why this map?</h2>
        <p>I built this map to help plan Nordic skiing and gravel rides, and to explore hiking routes as snow melts. The colors show estimated total snow depth, not a field measurement or a guarantee that a route is passable.</p>
      </section>
      <section>
        <h2>Where does the snow estimate come from?</h2>
        <p>Daily <a href="https://nsidc.org/data/g02158/versions/1">SNODAS</a> snow depth and snow water equivalent data start at roughly 1 km resolution. The model adjusts those estimates for elevation, slope direction, sun exposure, and tree cover using <a href="https://www.usgs.gov/3d-elevation-program">USGS 3DEP</a> elevation and <a href="https://www.mrlc.gov/">NLCD</a> tree canopy data. Each 30 m × 30 m cell shows a modeled estimate, not a snow measurement at that spot.</p>
        <p>The model uses hourly temperature and precipitation analyses to estimate how much snow fell or melted since the SNODAS snapshot. It then uses the <a href="https://www.weather.gov/mdl/ndfd_home">National Weather Service forecast</a> to estimate future changes. When weather data is missing, the model may use an earlier forecast or assume no new precipitation. Basemap attribution appears on the map.</p>
      </section>
      <section>
        <h2>How fresh are the frames?</h2>
        <p>Updates start twice a day, at 15:00 and 03:00 UTC. The first run starts about an hour after the usual daily SNODAS release. The map switches to the new estimates only after the full update passes validation. If an update fails, the previous forecast stays visible.</p>
        <p>The timeline starts with the SNODAS estimate for 06:00 UTC, then shows the estimate at the start of the forecast. Future frames are usually 12 hours apart and can extend up to seven days. Check the time on each frame, since the available forecast may be shorter.</p>
      </section>
      <section>
        <h2>Can I rely on a clear road or trail?</h2>
        <p>No. These estimates have not been validated as a local forecast. Wind can scour a ridge or pile snow into a gully within a single cell. The model does not account for wind redistribution, plowing, grooming, closures, or road maintenance. It is not avalanche, road safety, or route guidance. Check current conditions and official road, trail, weather, and avalanche information before going.</p>
        <p>{isPnw ? "Coverage is limited to Oregon, Washington, and Idaho; a transparent or missing layer does not establish that a place is snow-free." : "Coverage is limited to the Mt. Hood pilot area; a transparent or missing layer does not establish that a place is snow-free."}</p>
      </section>
      <section>
        <h2>How do I report conditions?</h2>
        <p>Choose “Report conditions” on the map and select the place where you saw the snow. You can also click a map point, inspect its estimate, and choose “Report conditions.” Adjust the pin or choose “Use my location” if you want the browser to request your device location. You can report a place different from your current location.</p>
        <p>Enter when you observed the conditions in your device’s local time, then choose the snow coverage. Depth, surface type, and notes are optional. Reports are private to the site owner and used to evaluate the snow model; they are not shown as public map markers. We store the location you report and the condition details, but don’t ask for your name or email. Device location is requested only when you choose “Use my location.”</p>
      </section>
      <section>
        <h2>Feedback and project details</h2>
        <p>Share feedback or report a problem by emailing <a href="mailto:feedback@winterterrain.com">feedback@winterterrain.com</a> or opening a <a href={`${repo}/issues`}>GitHub issue</a>. Issues are public, so avoid posting private information. Visit the <a href={repo}>project repository</a> for the model notes and source code.</p>
        <p>The map can request your device location when you choose “Locate me.” Map and inspection requests reach the services used to provide them. Condition reports are handled separately from public GitHub issues.</p>
      </section>
    </div>
  </main>;
}
