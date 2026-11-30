/**
 * static/js/location_select.js
 * Searchable cascading dropdowns for State > District > Market > Commodity.
 * Used across Land, Weather, Market, Recommend, and Profit pages.
 */
function setupCascade({ stateSelectId, districtSelectId, marketSelectId, commoditySelectId, initialValues = {}, onChange = null }) {
    const stateEl = document.getElementById(stateSelectId);
    const distEl = document.getElementById(districtSelectId);
    const mktEl = marketSelectId ? document.getElementById(marketSelectId) : null;
    const commEl = commoditySelectId ? document.getElementById(commoditySelectId) : null;

    if (!stateEl) return;

    // Load States
    fetch('/api/states')
        .then(res => res.json())
        .then(states => {
            stateEl.innerHTML = '<option value="">-- Select State --</option>';
            states.forEach(st => {
                const opt = document.createElement('option');
                opt.value = st;
                opt.textContent = st;
                if (initialValues.state && initialValues.state.toLowerCase() === st.toLowerCase()) {
                    opt.selected = true;
                }
                stateEl.appendChild(opt);
            });

            if (stateEl.value) {
                loadDistricts(stateEl.value, initialValues.district);
            }
        });

    stateEl.addEventListener('change', () => {
        loadDistricts(stateEl.value);
        if (onChange) onChange({ state: stateEl.value, district: '', market: '', commodity: '' });
    });

    function loadDistricts(selectedState, preselectDistrict = null) {
        if (!distEl) return;
        distEl.innerHTML = '<option value="">Loading districts...</option>';
        distEl.disabled = true;

        const url = selectedState ? `/api/districts?state=${encodeURIComponent(selectedState)}` : '/api/districts';
        fetch(url)
            .then(res => res.json())
            .then(districts => {
                distEl.innerHTML = '<option value="">-- Select District --</option>';
                districts.forEach(d => {
                    const opt = document.createElement('option');
                    opt.value = d;
                    opt.textContent = d;
                    if (preselectDistrict && preselectDistrict.toLowerCase() === d.toLowerCase()) {
                        opt.selected = true;
                    }
                    distEl.appendChild(opt);
                });
                distEl.disabled = false;

                if (mktEl) {
                    loadMarkets(selectedState, distEl.value, initialValues.market);
                }
            });
    }

    if (distEl) {
        distEl.addEventListener('change', () => {
            if (mktEl) loadMarkets(stateEl.value, distEl.value);
            if (onChange) onChange({ state: stateEl.value, district: distEl.value, market: '', commodity: '' });
        });
    }

    function loadMarkets(stateVal, districtVal, preselectMarket = null) {
        if (!mktEl) return;
        mktEl.innerHTML = '<option value="">Loading markets...</option>';
        mktEl.disabled = true;

        const url = `/api/markets?state=${encodeURIComponent(stateVal || '')}&district=${encodeURIComponent(districtVal || '')}`;
        fetch(url)
            .then(res => res.json())
            .then(markets => {
                mktEl.innerHTML = '<option value="">All Markets</option>';
                markets.forEach(m => {
                    const opt = document.createElement('option');
                    opt.value = m;
                    opt.textContent = m;
                    if (preselectMarket && preselectMarket.toLowerCase() === m.toLowerCase()) {
                        opt.selected = true;
                    }
                    mktEl.appendChild(opt);
                });
                mktEl.disabled = false;

                if (commEl) {
                    loadCommodities(stateVal, districtVal, mktEl.value, initialValues.commodity);
                }
            });
    }

    if (mktEl) {
        mktEl.addEventListener('change', () => {
            if (commEl) loadCommodities(stateEl.value, distEl.value, mktEl.value);
            if (onChange) onChange({ state: stateEl.value, district: distEl.value, market: mktEl.value, commodity: '' });
        });
    }

    function loadCommodities(stateVal, districtVal, marketVal, preselectCommodity = null) {
        if (!commEl) return;
        commEl.innerHTML = '<option value="">Loading commodities...</option>';
        commEl.disabled = true;

        const url = `/api/commodities?state=${encodeURIComponent(stateVal || '')}&district=${encodeURIComponent(districtVal || '')}&market=${encodeURIComponent(marketVal || '')}`;
        fetch(url)
            .then(res => res.json())
            .then(commodities => {
                commEl.innerHTML = '<option value="">-- Select Commodity --</option>';
                commodities.forEach(c => {
                    const opt = document.createElement('option');
                    opt.value = c;
                    opt.textContent = c;
                    if (preselectCommodity && preselectCommodity.toLowerCase() === c.toLowerCase()) {
                        opt.selected = true;
                    }
                    commEl.appendChild(opt);
                });
                commEl.disabled = false;
            });
    }

    if (commEl) {
        commEl.addEventListener('change', () => {
            if (onChange) onChange({ state: stateEl.value, district: distEl.value, market: mktEl ? mktEl.value : '', commodity: commEl.value });
        });
    }
}
