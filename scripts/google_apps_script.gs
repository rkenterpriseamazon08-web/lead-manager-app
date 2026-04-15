function doPost(e) {
  try {
    const payload = JSON.parse((e.postData && e.postData.contents) || "{}");
    const configuredSecret = PropertiesService.getScriptProperties().getProperty("LEAD_SYNC_SECRET") || "";

    if (configuredSecret && payload.secret !== configuredSecret) {
      throw new Error("Invalid shared secret.");
    }

    if (!payload.spreadsheetId) {
      throw new Error("Missing spreadsheetId.");
    }

    if (!payload.headers || !payload.headers.length) {
      throw new Error("Missing header row.");
    }

    const spreadsheet = SpreadsheetApp.openById(payload.spreadsheetId);
    const sheetName = payload.sheetName || "Leads";
    const sheet = spreadsheet.getSheetByName(sheetName) || spreadsheet.insertSheet(sheetName);
    const headers = payload.headers;
    const rows = payload.rows || [];
    const summary = payload.summary || {};
    const profile = payload.profile || {};
    const width = headers.length;

    const output = [headers]
      .concat(rows.length ? rows : [blankRow(width)])
      .concat([blankRow(width)])
      .concat(buildSummaryRows(summary, width, payload.syncedAt || ""));

    sheet.clear();
    sheet.getRange(1, 1, output.length, width).setValues(output);
    formatSheet(sheet, width, rows.length, profile, output.length);

    return jsonResponse({
      ok: true,
      sheetName: sheetName,
      rowCount: rows.length,
    });
  } catch (error) {
    return jsonResponse({
      ok: false,
      error: error.message || String(error),
    });
  }
}

function buildSummaryRows(summary, width, syncedAt) {
  const counts = summary.status_counts || {};
  return [
    rowWithWidth(["SUMMARY"], width),
    rowWithWidth(["Total Leads", summary.total_leads || 0], width),
    rowWithWidth(["Lead Status", "New", counts.New || 0], width),
    rowWithWidth(["", "Contacted", counts.Contacted || 0], width),
    rowWithWidth(["", "Quoted", counts.Quoted || 0], width),
    rowWithWidth(["", "Negotiation", counts.Negotiation || 0], width),
    rowWithWidth(["", "Won", counts.Won || 0], width),
    rowWithWidth(["", "Lost", counts.Lost || 0], width),
    rowWithWidth(["Follow-ups Due", summary.follow_ups_due || 0], width),
    rowWithWidth(["Needs Enrichment", summary.needs_enrichment || 0], width),
    rowWithWidth(["Total Pipeline Value", summary.total_pipeline_value || 0], width),
    rowWithWidth(["Last Synced", syncedAt], width),
  ];
}

function formatSheet(sheet, width, leadCount, profile, totalRows) {
  const headerBackground = profile.headerBackground || "#000000";
  const headerFontColor = profile.headerFontColor || "#FFD966";
  const columnWidths = profile.columnWidths || [];

  if (sheet.getFilter()) {
    sheet.getFilter().remove();
  }

  sheet.setFrozenRows(1);
  sheet.getRange(1, 1, 1, width)
    .setBackground(headerBackground)
    .setFontColor(headerFontColor)
    .setFontWeight("bold")
    .setHorizontalAlignment("center");

  const filterHeight = Math.max(leadCount + 1, 1);
  sheet.getRange(1, 1, filterHeight, width).createFilter();

  columnWidths.forEach(function (columnWidth, index) {
    if (columnWidth) {
      sheet.setColumnWidth(index + 1, Math.round(columnWidth * 7.2));
    }
  });

  if (leadCount > 0) {
    sheet.getRange(2, 11, leadCount, 1).setNumberFormat("#,##0");
    sheet.getRange(2, 12, leadCount, 2).setNumberFormat("dd/mm/yy");
    sheet.getRange(2, 1, leadCount, width).setVerticalAlignment("middle");
  }

  const summaryStart = leadCount + 3;
  const summaryHeight = totalRows - leadCount - 2;

  sheet.getRange(summaryStart, 1, 1, width)
    .setBackground(headerBackground)
    .setFontColor(headerFontColor)
    .setFontWeight("bold")
    .setHorizontalAlignment("center");

  if (summaryHeight > 1) {
    sheet.getRange(summaryStart + 1, 1, summaryHeight - 1, 1).setFontWeight("bold");
  }

  sheet.autoResizeRows(1, totalRows);
}

function rowWithWidth(values, width) {
  const row = blankRow(width);
  values.forEach(function (value, index) {
    row[index] = value;
  });
  return row;
}

function blankRow(width) {
  return new Array(width).fill("");
}

function jsonResponse(body) {
  return ContentService
    .createTextOutput(JSON.stringify(body))
    .setMimeType(ContentService.MimeType.JSON);
}
