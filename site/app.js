(function (root, factory) {
  if (typeof module === "object" && module.exports) {
    module.exports = factory();
  } else {
    root.CBAMCalcKit = factory();
  }
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  var CBAM_PHASE_IN = {
    2026: { cbamFactor: 0.025, freeAllocShare: 0.975, defaultMarkup: 0.10 },
    2027: { cbamFactor: 0.050, freeAllocShare: 0.950, defaultMarkup: 0.20 },
    2028: { cbamFactor: 0.100, freeAllocShare: 0.900, defaultMarkup: 0.30 },
    2029: { cbamFactor: 0.225, freeAllocShare: 0.775, defaultMarkup: 0.30 },
    2030: { cbamFactor: 0.485, freeAllocShare: 0.515, defaultMarkup: 0.30 },
    2031: { cbamFactor: 0.610, freeAllocShare: 0.390, defaultMarkup: 0.30 },
    2032: { cbamFactor: 0.735, freeAllocShare: 0.265, defaultMarkup: 0.30 },
    2033: { cbamFactor: 0.860, freeAllocShare: 0.140, defaultMarkup: 0.30 },
    2034: { cbamFactor: 1.000, freeAllocShare: 0.000, defaultMarkup: 0.30 }
  };

  var CN_CATALOG = [
    {
      cnCode: "7207 11 14",
      sector: "Iron & Steel",
      name: "Semi-finished carbon steel billets (<0.25% C)",
      unit: "t",
      defaultDirect: 1.92,
      defaultIndirect: 0.28,
      etsBenchmark: 1.37,
      indirectIncluded: false,
      massExemptEligible: true
    },
    {
      cnCode: "7208 51 20",
      sector: "Iron & Steel",
      name: "Hot-rolled flat steel products (>10mm)",
      unit: "t",
      defaultDirect: 2.08,
      defaultIndirect: 0.32,
      etsBenchmark: 1.44,
      indirectIncluded: false,
      massExemptEligible: true
    },
    {
      cnCode: "7214 20 00",
      sector: "Iron & Steel",
      name: "Concrete reinforcing bars (Rebar)",
      unit: "t",
      defaultDirect: 1.85,
      defaultIndirect: 0.35,
      etsBenchmark: 1.31,
      indirectIncluded: false,
      massExemptEligible: true
    },
    {
      cnCode: "7306 30 77",
      sector: "Iron & Steel",
      name: "Welded circular steel tubes and pipes",
      unit: "t",
      defaultDirect: 2.15,
      defaultIndirect: 0.36,
      etsBenchmark: 1.48,
      indirectIncluded: false,
      massExemptEligible: true
    },
    {
      cnCode: "7601 10 00",
      sector: "Aluminium",
      name: "Unwrought unalloyed primary aluminium",
      unit: "t",
      defaultDirect: 1.72,
      defaultIndirect: 6.45,
      etsBenchmark: 1.464,
      indirectIncluded: false,
      massExemptEligible: true
    },
    {
      cnCode: "7604 21 00",
      sector: "Aluminium",
      name: "Aluminium alloy hollow profiles",
      unit: "t",
      defaultDirect: 2.12,
      defaultIndirect: 6.80,
      etsBenchmark: 1.65,
      indirectIncluded: false,
      massExemptEligible: true
    },
    {
      cnCode: "7606 12 92",
      sector: "Aluminium",
      name: "Aluminium alloy plates, sheets & strip",
      unit: "t",
      defaultDirect: 2.05,
      defaultIndirect: 6.50,
      etsBenchmark: 1.60,
      indirectIncluded: false,
      massExemptEligible: true
    },
    {
      cnCode: "2523 10 00",
      sector: "Cement",
      name: "Cement clinker",
      unit: "t",
      defaultDirect: 0.84,
      defaultIndirect: 0.08,
      etsBenchmark: 0.766,
      indirectIncluded: true,
      massExemptEligible: true
    },
    {
      cnCode: "2523 29 00",
      sector: "Cement",
      name: "Grey Portland cement",
      unit: "t",
      defaultDirect: 0.78,
      defaultIndirect: 0.09,
      etsBenchmark: 0.693,
      indirectIncluded: true,
      massExemptEligible: true
    },
    {
      cnCode: "3102 10 10",
      sector: "Fertilisers",
      name: "Urea (>45% nitrogen by weight)",
      unit: "t",
      defaultDirect: 1.88,
      defaultIndirect: 0.14,
      etsBenchmark: 1.56,
      indirectIncluded: true,
      massExemptEligible: true
    },
    {
      cnCode: "3102 30 90",
      sector: "Fertilisers",
      name: "Ammonium nitrate",
      unit: "t",
      defaultDirect: 2.34,
      defaultIndirect: 0.16,
      etsBenchmark: 1.92,
      indirectIncluded: true,
      massExemptEligible: true
    },
    {
      cnCode: "3105 20 10",
      sector: "Fertilisers",
      name: "Mineral NPK fertilisers (>10% N)",
      unit: "t",
      defaultDirect: 1.95,
      defaultIndirect: 0.15,
      etsBenchmark: 1.62,
      indirectIncluded: true,
      massExemptEligible: true
    },
    {
      cnCode: "2804 10 00",
      sector: "Hydrogen",
      name: "Hydrogen (grey / steam methane reforming default)",
      unit: "t",
      defaultDirect: 9.85,
      defaultIndirect: 0.45,
      etsBenchmark: 6.84,
      indirectIncluded: false,
      massExemptEligible: false
    },
    {
      cnCode: "2716 00 00",
      sector: "Electricity",
      name: "Electrical energy (imported MWh grid default)",
      unit: "MWh",
      defaultDirect: 0.46,
      defaultIndirect: 0.00,
      etsBenchmark: 0.376,
      indirectIncluded: false,
      massExemptEligible: false
    }
  ];

  function round2(n) {
    return Math.round((Number(n) + Number.EPSILON) * 100) / 100;
  }

  function round3(n) {
    return Math.round((Number(n) + Number.EPSILON) * 1000) / 1000;
  }

  function num(v, fallback) {
    var parsed = Number(v);
    return Number.isFinite(parsed) ? parsed : (fallback || 0);
  }

  function findCnItem(cnCode) {
    for (var i = 0; i < CN_CATALOG.length; i++) {
      if (CN_CATALOG[i].cnCode === cnCode) return CN_CATALOG[i];
    }
    return CN_CATALOG[0];
  }

  function calculateCbamLiability(input) {
    var cnItem = findCnItem(input.cnCode);
    var year = Math.max(2026, Math.min(2034, Math.floor(num(input.reportingYear, 2026))));
    var schedule = CBAM_PHASE_IN[year] || CBAM_PHASE_IN[2026];

    var quantity = Math.max(0, num(input.quantity, 0));
    var dataMode = input.dataMode === "actual" ? "actual" : "default";
    var applyDefaultMarkup = input.applyDefaultMarkup !== undefined ? Boolean(input.applyDefaultMarkup) : true;
    var includeIndirect = input.includeIndirect !== undefined ? Boolean(input.includeIndirect) : cnItem.indirectIncluded;

    var baseDirect = Math.max(0, num(input.directIntensity, cnItem.defaultDirect));
    var baseIndirect = includeIndirect ? Math.max(0, num(input.indirectIntensity, cnItem.defaultIndirect)) : 0;
    var etsBenchmark = Math.max(0, num(input.etsBenchmark, cnItem.etsBenchmark));
    var etsPriceEur = Math.max(0, num(input.etsPriceEur, 75));
    var originCarbonPriceEur = Math.max(0, num(input.originCarbonPriceEur, 0));

    var markupRate = (dataMode === "default" && applyDefaultMarkup) ? schedule.defaultMarkup : 0;
    var effectiveDirect = baseDirect * (1 + markupRate);
    var effectiveIndirect = baseIndirect * (1 + markupRate);
    var totalSpecificIntensity = effectiveDirect + effectiveIndirect;

    var totalEmbeddedEmissions = quantity * totalSpecificIntensity;
    var freeAllocationPerUnit = etsBenchmark * schedule.freeAllocShare;
    var chargeablePerUnit = Math.max(0, totalSpecificIntensity - freeAllocationPerUnit);
    var certificatesRequired = quantity * chargeablePerUnit;

    var grossCostEur = certificatesRequired * etsPriceEur;
    var originCreditEur = Math.min(grossCostEur, certificatesRequired * originCarbonPriceEur);
    var netLiabilityEur = Math.max(0, grossCostEur - originCreditEur);
    var costPerUnitEur = quantity > 0 ? netLiabilityEur / quantity : 0;

    var actualSpecificNoMarkup = baseDirect + baseIndirect;
    var actualChargeablePerUnit = Math.max(0, actualSpecificNoMarkup - freeAllocationPerUnit);
    var actualCertificates = quantity * actualChargeablePerUnit;
    var actualNetEur = Math.max(0, actualCertificates * etsPriceEur - Math.min(actualCertificates * etsPriceEur, actualCertificates * originCarbonPriceEur));
    var potentialSupplierSavingEur = dataMode === "default" ? Math.max(0, netLiabilityEur - actualNetEur) : 0;

    var deMinimisExempt = Boolean(cnItem.massExemptEligible && quantity > 0 && quantity < 50);

    var projection = [];
    for (var yr = 2026; yr <= 2034; yr++) {
      var st = CBAM_PHASE_IN[yr];
      var mRate = (dataMode === "default" && applyDefaultMarkup) ? st.defaultMarkup : 0;
      var yrIntensity = (baseDirect + baseIndirect) * (1 + mRate);
      var yrFreeAlloc = etsBenchmark * st.freeAllocShare;
      var yrChargeable = Math.max(0, yrIntensity - yrFreeAlloc);
      var yrCerts = quantity * yrChargeable;
      var yrGross = yrCerts * etsPriceEur;
      var yrCredit = Math.min(yrGross, yrCerts * originCarbonPriceEur);
      var yrNet = Math.max(0, yrGross - yrCredit);
      projection.push({
        year: yr,
        cbamFactorPct: round2(st.cbamFactor * 100),
        freeAllocPct: round2(st.freeAllocShare * 100),
        defaultMarkupPct: round2(mRate * 100),
        certificatesRequired: round2(yrCerts),
        netLiabilityEur: round2(yrNet)
      });
    }

    return {
      cnCode: cnItem.cnCode,
      sector: cnItem.sector,
      productName: cnItem.name,
      unit: cnItem.unit,
      reportingYear: year,
      dataMode: dataMode,
      quantity: round2(quantity),
      cbamFactorPct: round2(schedule.cbamFactor * 100),
      freeAllocPct: round2(schedule.freeAllocShare * 100),
      defaultMarkupPct: round2(markupRate * 100),
      effectiveSpecificIntensity: round3(totalSpecificIntensity),
      freeAllocationPerUnit: round3(freeAllocationPerUnit),
      chargeablePerUnit: round3(chargeablePerUnit),
      totalEmbeddedEmissions: round2(totalEmbeddedEmissions),
      certificatesRequired: round2(certificatesRequired),
      grossCostEur: round2(grossCostEur),
      originCreditEur: round2(originCreditEur),
      netLiabilityEur: round2(netLiabilityEur),
      costPerUnitEur: round2(costPerUnitEur),
      potentialSupplierSavingEur: round2(potentialSupplierSavingEur),
      deMinimisExempt: deMinimisExempt,
      massExemptEligible: cnItem.massExemptEligible,
      projection: projection
    };
  }

  function buildCsvExport(res) {
    var lines = [
      "CBAM_Calc_Kit_Estimate,Value,Notes",
      "Reporting_Year," + res.reportingYear + ",Definitive period (Reg. (EU) 2023/956 & 2026/1740)",
      "Sector," + '"' + res.sector + '"' + "," + res.cnCode,
      "Product," + '"' + res.productName + '"' + ",Unit=" + res.unit,
      "Quantity," + res.quantity + "," + res.unit,
      "Emissions_Mode," + res.dataMode + ",Default markup=" + res.defaultMarkupPct + "%",
      "Effective_Intensity_tCO2e_per_unit," + res.effectiveSpecificIntensity + ",Includes markup if default",
      "Free_Allocation_Deduction_tCO2e_per_unit," + res.freeAllocationPerUnit + ",Free alloc=" + res.freeAllocPct + "%",
      "Chargeable_Certificates," + res.certificatesRequired + ",1 certificate = 1 tCO2e",
      "Gross_Certificate_Cost_EUR," + res.grossCostEur + ",Before origin carbon credit",
      "Origin_Carbon_Price_Credit_EUR," + res.originCreditEur + ",Art. 9 deductible credit",
      "Net_Estimated_CBAM_Liability_EUR," + res.netLiabilityEur + ",Cost per unit=" + res.costPerUnitEur + " EUR",
      "",
      "Year,CBAM_Factor_Pct,Free_Allocation_Pct,Default_Markup_Pct,Certificates_Required,Net_Liability_EUR"
    ];
    for (var i = 0; i < res.projection.length; i++) {
      var p = res.projection[i];
      lines.push(
        p.year + "," + p.cbamFactorPct + "," + p.freeAllocPct + "," + p.defaultMarkupPct + "," + p.certificatesRequired + "," + p.netLiabilityEur
      );
    }
    return lines.join("\n") + "\n";
  }

  function initBrowser() {
    if (typeof document === "undefined") return;
    var form = document.getElementById("cbam-form");
    if (!form) return;

    var cnSelect = document.getElementById("cnCode");
    for (var i = 0; i < CN_CATALOG.length; i++) {
      var item = CN_CATALOG[i];
      var opt = document.createElement("option");
      opt.value = item.cnCode;
      opt.textContent = item.cnCode + " | " + item.sector + " - " + item.name;
      cnSelect.appendChild(opt);
    }

    function fmtEur(v) {
      return "€" + Number(v || 0).toLocaleString("en-GB", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    }
    function fmtNum(v, dp) {
      return Number(v || 0).toLocaleString("en-GB", { minimumFractionDigits: dp, maximumFractionDigits: dp });
    }
    function setText(id, txt) {
      var el = document.getElementById(id);
      if (el) el.textContent = txt;
    }

    function syncPresetFromCn() {
      var item = findCnItem(cnSelect.value);
      form.elements.directIntensity.value = item.defaultDirect;
      form.elements.indirectIntensity.value = item.defaultIndirect;
      form.elements.etsBenchmark.value = item.etsBenchmark;
      form.elements.includeIndirect.checked = item.indirectIncluded;
      setText("unit-badge", item.unit === "MWh" ? "MWh" : "tonnes");
    }

    var lastResult = null;
    function render() {
      var res = calculateCbamLiability({
        cnCode: form.elements.cnCode.value,
        reportingYear: form.elements.reportingYear.value,
        quantity: form.elements.quantity.value,
        dataMode: form.elements.dataMode.value,
        applyDefaultMarkup: form.elements.applyDefaultMarkup.checked,
        includeIndirect: form.elements.includeIndirect.checked,
        directIntensity: form.elements.directIntensity.value,
        indirectIntensity: form.elements.indirectIntensity.value,
        etsBenchmark: form.elements.etsBenchmark.value,
        etsPriceEur: form.elements.etsPriceEur.value,
        originCarbonPriceEur: form.elements.originCarbonPriceEur.value
      });
      lastResult = res;

      setText("out-net-eur", fmtEur(res.netLiabilityEur));
      setText("out-net-sub", fmtNum(res.certificatesRequired, 2) + " CBAM certificates (" + fmtEur(res.costPerUnitEur) + " per " + res.unit + ")");
      setText("out-embedded", fmtNum(res.totalEmbeddedEmissions, 2) + " tCO2e");
      setText("out-intensity", fmtNum(res.effectiveSpecificIntensity, 3) + " tCO2e/" + res.unit + " (+" + res.defaultMarkupPct.toFixed(0) + "% markup)");
      setText("out-free-alloc", fmtNum(res.freeAllocationPerUnit, 3) + " tCO2e/" + res.unit + " (" + res.freeAllocPct.toFixed(1) + "% free)");
      setText("out-chargeable", fmtNum(res.chargeablePerUnit, 3) + " tCO2e/" + res.unit);
      setText("out-certs", fmtNum(res.certificatesRequired, 2) + " certificates");
      setText("out-gross-eur", fmtEur(res.grossCostEur));
      setText("out-credit-eur", "-" + fmtEur(res.originCreditEur));
      setText("out-supplier-saving", res.dataMode === "default" ? fmtEur(res.potentialSupplierSavingEur) : "Using verified data");

      var banner = document.getElementById("out-banner");
      if (banner) {
        if (res.deMinimisExempt) {
          banner.className = "status-banner is-good";
          banner.textContent = "Shipment under 50 tonnes cumulative mass: check Reg. (EU) 2025/2083 de minimis exemption if total annual EU imports stay below 50 tonnes.";
        } else if (res.dataMode === "default" && res.potentialSupplierSavingEur > 0) {
          banner.className = "status-banner is-warn";
          banner.textContent = "Default-value markup (+" + res.defaultMarkupPct.toFixed(0) + "%) adds " + fmtEur(res.potentialSupplierSavingEur) + " extra cost vs supplier verified emissions.";
        } else {
          banner.className = "status-banner is-good";
          banner.textContent = "Estimated " + res.reportingYear + " liability reflects " + res.cbamFactorPct.toFixed(1) + "% CBAM phase-in factor (" + res.freeAllocPct.toFixed(1) + "% EU ETS free allocation).";
        }
      }

      var tbody = document.getElementById("phasein-body");
      if (tbody) {
        tbody.innerHTML = "";
        for (var j = 0; j < res.projection.length; j++) {
          var row = res.projection[j];
          var tr = document.createElement("tr");
          if (row.year === res.reportingYear) tr.className = "is-highlight";
          tr.innerHTML =
            "<td>" + row.year + "</td>" +
            "<td class=\"num\">" + row.cbamFactorPct.toFixed(1) + "%</td>" +
            "<td class=\"num\">" + row.freeAllocPct.toFixed(1) + "%</td>" +
            "<td class=\"num\">+" + row.defaultMarkupPct.toFixed(0) + "%</td>" +
            "<td class=\"num\">" + fmtNum(row.certificatesRequired, 2) + "</td>" +
            "<td class=\"num\"><strong>" + fmtEur(row.netLiabilityEur) + "</strong></td>";
          tbody.appendChild(tr);
        }
      }
    }

    cnSelect.addEventListener("change", function () {
      syncPresetFromCn();
      render();
    });

    var presetBtns = document.querySelectorAll(".preset-btn[data-cn]");
    presetBtns.forEach(function (btn) {
      btn.addEventListener("click", function () {
        presetBtns.forEach(function (b) { b.classList.remove("is-active"); });
        btn.classList.add("is-active");
        cnSelect.value = btn.getAttribute("data-cn");
        form.elements.quantity.value = btn.getAttribute("data-qty") || "250";
        form.elements.dataMode.value = btn.getAttribute("data-mode") || "default";
        syncPresetFromCn();
        render();
      });
    });

    form.addEventListener("input", render);
    form.addEventListener("change", render);

    var csvBtn = document.getElementById("export-csv-btn");
    if (csvBtn) {
      csvBtn.addEventListener("click", function () {
        if (!lastResult) return;
        var csv = buildCsvExport(lastResult);
        var blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
        var url = URL.createObjectURL(blob);
        var a = document.createElement("a");
        a.href = url;
        a.download = "cbam-estimate-" + lastResult.reportingYear + "-" + lastResult.cnCode.replace(/\s+/g, "") + ".csv";
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      });
    }

    syncPresetFromCn();
    render();
  }

  if (typeof document !== "undefined") {
    document.addEventListener("DOMContentLoaded", initBrowser);
  }

  return {
    CBAM_PHASE_IN: CBAM_PHASE_IN,
    CN_CATALOG: CN_CATALOG,
    calculateCbamLiability: calculateCbamLiability,
    buildCsvExport: buildCsvExport
  };
});
