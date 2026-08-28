const root = document.querySelector('#results');
const requestData = JSON.parse(
    sessionStorage.getItem('trip_request') || 'null'
);

const token = localStorage.getItem('wayfinder_token');

const money = (n) =>
    `₹${Math.round(n).toLocaleString('en-IN')}`;

const escapeHtml = (v) =>
    String(v).replace(
        /[&<>'"]/g,
        (c) => ({
            '&': '&amp;',
            '<': '&lt;',
            '>': '&gt;',
            "'": '&#39;',
            '"': '&quot;'
        }[c])
    );

function progress() {
    root.innerHTML = `
        <div class="planner-intro">
            <div class="eyebrow">YOUR TRIP IS TAKING SHAPE</div>

            <h1>
                Making the<br>
                <i>pieces fit.</i>
            </h1>

            <p id="status">
                Understanding your travel brief…
            </p>
        </div>

        <div class="panel" style="margin-top:40px">
            <div class="eyebrow">AGENT WORKFLOW</div>
            <p id="steps">
                • Travel Manager: understanding requirements
            </p>
        </div>
    `;

    const steps = [
        'Accommodation Agent: finding the right base',
        'Activity Agent: shaping each day',
        'Budget Agent: checking the numbers',
        'Itinerary Agent: composing your field guide'
    ];

    let i = 0;

    const t = setInterval(() => {
        document.querySelector('#status').textContent = steps[i];

        document.querySelector('#steps').innerHTML +=
            `<br>• ${steps[i]}`;

        if (++i === steps.length) {
            clearInterval(t);
        }
    }, 620);
}

function researchCard(r) {
    if (!r?.enabled || !r.summary) {
        return '';
    }

    const links = (r.sources || [])
        .filter((s) => /^https?:\/\/.*/.test(s.url))
        .map(
            (s) => `
                <a
                    href="${escapeHtml(s.url)}"
                    target="_blank"
                    rel="noopener noreferrer"
                >
                    ${escapeHtml(s.title)} ↗
                </a>
            `
        )
        .join('');

    return `
        <article class="panel research">
            <div class="eyebrow">
                CURRENT DESTINATION RESEARCH
            </div>

            <h2>What’s useful to know</h2>

            <p>
                ${escapeHtml(r.summary)}
            </p>

            ${
                links
                    ? `<div class="sources">${links}</div>`
                    : ''
            }
        </article>
    `;
}

function render(p) {
    sessionStorage.setItem(
        'trip_plan',
        JSON.stringify(p)
    );

    const {
        overview: o,
        budget: b,
        accommodation: a
    } = p;

    const days = p.itinerary.days
        .map(
            (d) => `
                <article class="day">
                    <div class="day-number">
                        DAY ${String(d.day).padStart(2, '0')}
                        <br>
                        <br>
                        ${money(d.estimated_cost)}
                        <br>
                        ACTIVITIES
                    </div>

                    <div class="day-content">
                        <div>
                            <small>MORNING</small>
                            ${d.morning}
                        </div>

                        <div>
                            <small>AFTERNOON</small>
                            ${d.afternoon}
                        </div>

                        <div>
                            <small>EVENING</small>
                            ${d.evening}
                        </div>
                    </div>
                </article>
            `
        )
        .join('');

    root.innerHTML = `
        <section class="result-head">
            <div>
                <div class="eyebrow">
                    YOUR WAYFINDER BRIEF
                </div>

                <h1>
                    ${o.destination},<br>
                    <i>at your pace.</i>
                </h1>
            </div>

            <div class="result-meta">
                ${o.source.toUpperCase()}
                →
                ${o.destination.toUpperCase()}
                <br>

                ${o.start_date} — ${o.end_date}
                <br>

                ${o.travelers}
                TRAVELER${o.travelers > 1 ? 'S' : ''}
                ·
                ${o.travel_style.toUpperCase()}
            </div>
        </section>

        ${
            p.budget_exceeded
                ? `
                    <div class="notice">
                        We tried three leaner versions, but this itinerary
                        still sits above your stated budget. The estimates
                        below are transparent so you can adjust the brief.
                    </div>
                `
                : ''
        }

        <section class="overview-grid">

            <article class="panel">
                <div class="eyebrow">YOUR BASE</div>

                <h2>${a.name}</h2>

                <p>
                    ${a.location}
                    <br>
                    ★ ${a.rating} rating
                </p>

                <div class="stay-cost">
                    ${money(a.estimated_cost)}
                </div>

                <p>
                    ${a.reason}
                </p>
            </article>

            <article class="panel">
                <div class="eyebrow">THE APPROACH</div>

                <h2>${p.itinerary.title}</h2>

                <p>
                    ${p.itinerary.note}
                </p>

                <p>
                    <b>
                        ${p.replanning.length}
                        planning pass${p.replanning.length > 1 ? 'es' : ''}
                    </b>
                    were used to check your budget.
                </p>
            </article>

            ${researchCard(p.research)}

            <article class="panel budget">
                <div class="eyebrow">ESTIMATED SPEND</div>

                <h2>
                    ${money(b.total_cost)}
                    <small style="font:13px 'DM Sans';color:#65736d">
                        of ${money(b.budget)}
                    </small>
                </h2>

                <div class="bar">
                    <i
                        style="width:${Math.min(
                            100,
                            (b.total_cost / b.budget) * 100
                        )}%"
                    ></i>
                </div>

                <div class="budget-numbers">
                    <span>
                        ${
                            b.within_budget
                                ? money(b.remaining) + ' remaining'
                                : money(-b.remaining) + ' over budget'
                        }
                    </span>

                    <span>
                        Estimated, not booked
                    </span>
                </div>

                <div class="breakdown">
                    <div>
                        Transport
                        <strong>${money(b.transport)}</strong>
                    </div>

                    <div>
                        Stay
                        <strong>${money(b.accommodation)}</strong>
                    </div>

                    <div>
                        Food
                        <strong>${money(b.food)}</strong>
                    </div>

                    <div>
                        Activities
                        <strong>${money(b.activities)}</strong>
                    </div>

                    <div>
                        Misc.
                        <strong>${money(b.misc)}</strong>
                    </div>
                </div>
            </article>

        </section>

        <section class="itinerary-title">
            <div class="eyebrow">DAY BY DAY</div>

            <h2>Your itinerary</h2>

            <p>
                Each day has room to breathe. Treat this as a starting point,
                not a stopwatch.
            </p>
        </section>

        ${days}

        <p class="notice">
            All figures are estimates and nothing has been booked.
            Check availability and current prices before you travel.
        </p>
    `;
}

async function run() {
    if (!requestData) {
        const saved = JSON.parse(
            sessionStorage.getItem('trip_plan') || 'null'
        );

        return saved
            ? render(saved)
            : location.assign('/planner.html');
    }

    if (!token) {
        return location.assign('/login.html');
    }

    progress();

    try {
        const response = await fetch('/api/trips/plan', {
            method: 'POST',

            headers: {
                'Content-Type': 'application/json',
                'Authorization': 'Bearer ' + token
            },

            body: JSON.stringify(requestData)
        });

        const data = await response.json();

        if (!response.ok) {
            throw Error(data.error);
        }

        setTimeout(() => {
            render(data);
        }, 2700);

    } catch (error) {
        root.innerHTML = `
            <div class="notice">
                ${error.message}
                <a href="/planner.html">
                    Return to the trip brief.
                </a>
            </div>
        `;
    }
}

run();