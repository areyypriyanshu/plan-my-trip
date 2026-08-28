const list = document.querySelector('#trip-list');
const token = localStorage.getItem('wayfinder_token');
const money = (n) =>
    `₹${Math.round(n).toLocaleString('en-IN')}`;

async function load() {
    if (!token) {
        list.innerHTML = `
            <p>
                Sign in to keep a record of your travel briefs.
                <a href="/login.html">Sign in →</a>
            </p>
        `;
        return;
    }

    let r = await fetch('/api/trips', {
        headers: {
            Authorization: 'Bearer ' + token
        }
    });

    if (!r.ok) return;

    let trips = await r.json();

    list.innerHTML = trips.length
        ? trips
              .map(
                  (t) => `
                    <article class="trip-item">
                        <div>
                            <h2>${t.destination}</h2>
                            <p>
                                ${t.start_date} — ${t.end_date}
                                · Budget ${money(t.budget)}
                                · Estimate ${money(t.total)}
                            </p>
                        </div>

                        <button
                            class="link-button"
                            onclick="openTrip(${t.id})"
                        >
                            View →
                        </button>

                        <button
                            class="link-button"
                            onclick="removeTrip(${t.id})"
                        >
                            Remove
                        </button>
                    </article>
                `
              )
              .join('')
        : `
            <div class="panel">
                <h2>Your travel file is empty.</h2>
                <p>
                    Start with a destination and we’ll make it feel real.
                </p>
                <a class="button" href="/planner.html">
                    Plan a trip →
                </a>
            </div>
        `;
}

async function openTrip(id) {
    let r = await fetch('/api/trips/' + id, {
        headers: {
            Authorization: 'Bearer ' + token
        }
    });

    sessionStorage.setItem(
        'trip_plan',
        JSON.stringify(await r.json())
    );

    location = '/results.html';
}

async function removeTrip(id) {
    await fetch('/api/trips/' + id, {
        method: 'DELETE',
        headers: {
            Authorization: 'Bearer ' + token
        }
    });

    load();
}

load();