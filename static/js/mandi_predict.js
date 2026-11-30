/**
 * static/js/mandi_predict.js
 * Frontend logic for Mandi Price Prediction page
 */
document.addEventListener('DOMContentLoaded', () => {
    const cropSelect = document.getElementById('select-crop');
    const stateSelect = document.getElementById('select-state');
    const districtSelect = document.getElementById('select-district');
    const marketSelect = document.getElementById('select-market');
    const form = document.getElementById('mandi-form');
    const btnUseLand = document.getElementById('btn-use-land');
    const loadingElem = document.getElementById('mandi-loading');
    const resultsElem = document.getElementById('mandi-results');
    const btnBroaden = document.getElementById('btn-broaden-forecast');

    let mandiChart = null;

    // 1. Initial Load of Master Dropdowns
    fetchLocations();

    function fetchLocations(selectedState = '', selectedDistrict = '') {
        const url = `/api/mandi/locations?state=${encodeURIComponent(selectedState)}&district=${encodeURIComponent(selectedDistrict)}`;
        fetch(url)
            .then(res => res.json())
            .then(data => {
                // Populate Commodities if empty
                if (cropSelect.options.length <= 1 && data.commodities) {
                    cropSelect.innerHTML = '<option value="">Select a crop...</option>';
                    data.commodities.forEach(c => {
                        const opt = document.createElement('option');
                        opt.value = c;
                        opt.textContent = c === "Paddy (Dhan) (Common)" ? "Rice / Paddy (Dhan)" : c;
                        cropSelect.appendChild(opt);
                    });
                }

                // Populate States if empty
                if (stateSelect.options.length <= 1 && data.states) {
                    stateSelect.innerHTML = '<option value="">All states</option>';
                    data.states.forEach(s => {
                        const opt = document.createElement('option');
                        opt.value = s;
                        opt.textContent = s;
                        stateSelect.appendChild(opt);
                    });
                }

                // Populate Districts
                const currentDistVal = districtSelect.value;
                districtSelect.innerHTML = '<option value="">All districts</option>';
                if (data.districts && data.districts.length > 0) {
                    data.districts.forEach(d => {
                        const opt = document.createElement('option');
                        opt.value = d;
                        opt.textContent = d;
                        if (d === currentDistVal || d === selectedDistrict) opt.selected = true;
                        districtSelect.appendChild(opt);
                    });
                }

                // Populate Markets
                const currentMktVal = marketSelect.value;
                marketSelect.innerHTML = '<option value="">All mandis</option>';
                if (data.markets && data.markets.length > 0) {
                    data.markets.forEach(m => {
                        const opt = document.createElement('option');
                        opt.value = m;
                        opt.textContent = m;
                        if (m === currentMktVal) opt.selected = true;
                        marketSelect.appendChild(opt);
                    });
                }
            })
            .catch(err => console.error("Error fetching mandi locations:", err));
    }

    // Cascading state change
    stateSelect.addEventListener('change', () => {
        fetchLocations(stateSelect.value, '');
    });

    // Cascading district change
    districtSelect.addEventListener('change', () => {
        fetchLocations(stateSelect.value, districtSelect.value);
    });

    // Use my land button
    if (btnUseLand) {
        btnUseLand.addEventListener('click', () => {
            const lState = btnUseLand.dataset.state || '';
            const lDist = btnUseLand.dataset.district || '';
            const lCrop = btnUseLand.dataset.crop || '';

            if (lCrop) {
                // Find matching crop option or select directly (handle Rice -> Paddy alias)
                const cropTarget = (lCrop.toLowerCase() === 'rice' || lCrop.toLowerCase() === 'dhan') ? 'paddy' : lCrop.toLowerCase();
                for (let i = 0; i < cropSelect.options.length; i++) {
                    if (cropSelect.options[i].value.toLowerCase().includes(cropTarget)) {
                        cropSelect.selectedIndex = i;
                        break;
                    }
                }
            }

            if (lState) {
                stateSelect.value = lState;
                fetchLocations(lState, lDist);
            }
        });
    }

    // Broaden forecast button click
    if (btnBroaden) {
        btnBroaden.addEventListener('click', () => {
            marketSelect.value = '';
            districtSelect.value = '';
            form.dispatchEvent(new Event('submit'));
        });
    }

    // Submit / Check Price
    form.addEventListener('submit', (e) => {
        e.preventDefault();
        const commodity = cropSelect.value;
        if (!commodity) return;

        const state = stateSelect.value;
        const district = districtSelect.value;
        const market = marketSelect.value;

        loadingElem.classList.remove('hidden');
        resultsElem.classList.add('hidden');

        const query = new URLSearchParams({
            commodity: commodity,
            state: state,
            district: district,
            market: market
        });

        fetch(`/api/mandi/predict?${query.toString()}`)
            .then(res => res.json())
            .then(data => {
                loadingElem.classList.add('hidden');
                resultsElem.classList.remove('hidden');
                renderResults(data);
            })
            .catch(err => {
                loadingElem.classList.add('hidden');
                alert("Error fetching price details. Please try again.");
            });
    });

    function renderResults(data) {
        // Location Description
        document.getElementById('res-place-description').textContent = data.place_description || 'Selected Location';

        // Freshness Chip
        const chip = document.getElementById('res-freshness-chip');
        const dot = document.getElementById('res-freshness-dot');
        const text = document.getElementById('res-freshness-text');

        const latest = data.latest_price;
        if (latest) {
            const days = latest.days_ago || 0;
            if (days <= 3) {
                chip.className = "inline-flex items-center space-x-1.5 px-3 py-1 rounded-full font-semibold bg-green-50 text-green-700 border border-green-200";
                dot.className = "w-2 h-2 rounded-full bg-green-500";
                text.textContent = days === 0 ? "Fresh: Today" : `Fresh: ${days} day(s) ago (${latest.date})`;
            } else if (days <= 7) {
                chip.className = "inline-flex items-center space-x-1.5 px-3 py-1 rounded-full font-semibold bg-amber-50 text-amber-700 border border-amber-200";
                dot.className = "w-2 h-2 rounded-full bg-amber-500";
                text.textContent = `Recent: ${days} days ago (${latest.date})`;
            } else {
                chip.className = "inline-flex items-center space-x-1.5 px-3 py-1 rounded-full font-semibold bg-red-50 text-red-700 border border-red-200";
                dot.className = "w-2 h-2 rounded-full bg-red-500";
                text.textContent = `Older Data: ${latest.date}`;
            }

            // Card A values
            document.getElementById('cardA-price-quintal').textContent = `Rs. ${latest.modal_price.toLocaleString()}`;
            document.getElementById('cardA-price-kg').textContent = `Rs. ${(latest.modal_price / 100.0).toFixed(2)} per kg`;
            document.getElementById('cardA-range').textContent = `Rs. ${latest.min_price.toLocaleString()} - ${latest.max_price.toLocaleString()}`;
            document.getElementById('cardA-date-ago').textContent = days === 0 ? "Reported today" : `${days} day(s) ago`;

            const disc = document.getElementById('cardA-disclaimer');
            if (latest.disclaimer) {
                disc.textContent = latest.disclaimer;
                disc.classList.remove('hidden');
            } else {
                disc.classList.add('hidden');
            }
        }

        // Card B: Forecast
        const cardBAvailable = document.getElementById('cardB-content-available');
        const cardBApology = document.getElementById('cardB-content-apology');
        const forecast = data.forecast;

        if (forecast && forecast.available) {
            cardBAvailable.classList.remove('hidden');
            cardBApology.classList.add('hidden');

            document.getElementById('cardB-price-day7').textContent = `Rs. ${forecast.predicted_price_day7.toLocaleString()}`;
            
            const pctElem = document.getElementById('cardB-pct-change');
            const sign = forecast.percent_change >= 0 ? '+' : '';
            pctElem.textContent = `${sign}${forecast.percent_change}% vs latest`;
            
            const trendMsg = document.getElementById('cardB-trend-message');
            const trendIcon = document.getElementById('cardB-trend-icon');
            trendMsg.textContent = forecast.trend_message;

            if (forecast.trend_color === 'green') {
                pctElem.className = "text-sm font-semibold text-green-600 mt-0.5";
                trendMsg.className = "font-semibold text-green-600";
                trendIcon.className = "w-12 h-12 rounded-2xl bg-green-50 text-green-600 flex items-center justify-center text-xl";
                trendIcon.innerHTML = '<i class="fa-solid fa-arrow-trend-up"></i>';
            } else if (forecast.trend_color === 'red') {
                pctElem.className = "text-sm font-semibold text-red-600 mt-0.5";
                trendMsg.className = "font-semibold text-red-600";
                trendIcon.className = "w-12 h-12 rounded-2xl bg-red-50 text-red-600 flex items-center justify-center text-xl";
                trendIcon.innerHTML = '<i class="fa-solid fa-arrow-trend-down"></i>';
            } else {
                pctElem.className = "text-sm font-semibold text-gray-500 mt-0.5";
                trendMsg.className = "font-semibold text-gray-500";
                trendIcon.className = "w-12 h-12 rounded-2xl bg-gray-50 text-gray-500 flex items-center justify-center text-xl";
                trendIcon.innerHTML = '<i class="fa-solid fa-minus"></i>';
            }

            document.getElementById('cardB-likely-range').textContent = `Rs. ${forecast.range_min.toLocaleString()} - ${forecast.range_max.toLocaleString()}`;
        } else {
            // Show apology message
            cardBAvailable.classList.add('hidden');
            cardBApology.classList.remove('hidden');

            const reasonElem = document.getElementById('cardB-apology-reason');
            reasonElem.textContent = forecast ? (forecast.reason || "Recent observations are missing") : "No forecast available";

            if (forecast && forecast.can_broaden) {
                btnBroaden.classList.remove('hidden');
            } else {
                btnBroaden.classList.add('hidden');
            }
        }

        // Card C: Chart.js Line Chart
        renderChart(data.history_chart || [], forecast);
    }

    function renderChart(history, forecast) {
        const ctx = document.getElementById('mandiChart').getContext('2d');
        if (mandiChart) {
            mandiChart.destroy();
        }

        const labels = history.map(h => h.date);
        const actualPrices = history.map(h => h.price);
        const forecastPrices = history.map(() => null);

        // If forecast available, append the 7 future days
        if (forecast && forecast.available && forecast.daily_forecasts) {
            // Connect the last actual point to the forecast line
            if (actualPrices.length > 0) {
                forecastPrices[forecastPrices.length - 1] = actualPrices[actualPrices.length - 1];
            }
            forecast.daily_forecasts.forEach(f => {
                labels.push(f.date);
                actualPrices.push(null);
                forecastPrices.push(f.price);
            });
        }

        mandiChart = new Chart(ctx, {
            type: 'line',
            data: {
                labels: labels,
                datasets: [
                    {
                        label: 'Actual price',
                        data: actualPrices,
                        borderColor: '#16a34a',
                        backgroundColor: 'rgba(22, 163, 74, 0.08)',
                        borderWidth: 2.5,
                        pointRadius: 2,
                        tension: 0.2,
                        fill: true
                    },
                    {
                        label: 'Estimated price',
                        data: forecastPrices,
                        borderColor: '#f59e0b',
                        borderDash: [5, 5],
                        borderWidth: 2.5,
                        pointRadius: 3,
                        pointBackgroundColor: '#f59e0b',
                        tension: 0.2,
                        fill: false
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: 'top',
                        labels: {
                            font: { family: 'Poppins', size: 12 },
                            usePointStyle: true
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                return `Rs. ${context.raw ? context.raw.toLocaleString() : '--'} / quintal`;
                            }
                        }
                    }
                },
                scales: {
                    y: {
                        title: {
                            display: true,
                            text: 'Rs per quintal',
                            font: { family: 'Poppins', size: 11 }
                        },
                        ticks: {
                            callback: function(val) { return `Rs. ${val.toLocaleString()}`; }
                        }
                    },
                    x: {
                        ticks: {
                            maxTicksLimit: 8,
                            font: { family: 'Poppins', size: 10 }
                        }
                    }
                }
            }
        });
    }
});
