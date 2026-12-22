const form = document.getElementById("extract-form");
const inputText = document.getElementById("input-text");
const submitButton = document.getElementById("submit-btn");

const statusMessage = document.getElementById("status-message");
const resultName = document.getElementById("result-name");
const resultDate = document.getElementById("result-date");
const resultAmount = document.getElementById("result-amount");

const DEFAULT_API_BASE = "http://127.0.0.1:8000";

function getApiBase() {
  // Allow overriding via a global (useful for simple deployments) without hardcoding secrets.
  if (window.APP_CONFIG && typeof window.APP_CONFIG.API_BASE_URL === "string") {
    return window.APP_CONFIG.API_BASE_URL.replace(/\/$/, "");
  }
  return DEFAULT_API_BASE;
}

function setStatus(message, type = "info") {
  statusMessage.textContent = message;
  statusMessage.dataset.type = type;
}

function setLoading(isLoading) {
  submitButton.disabled = isLoading;
  submitButton.textContent = isLoading ? "Extracting..." : "Extract Information";
  inputText.readOnly = isLoading;
}

function resetResults() {
  resultName.textContent = "--";
  resultDate.textContent = "--";
  resultAmount.textContent = "--";
}

function renderResult(data) {
  resultName.textContent = data.name ?? "Not found";
  resultDate.textContent = data.date ?? "Not found";
  if (data.amount === null || data.amount === undefined || data.amount === "") {
    resultAmount.textContent = "Not found";
  } else {
    const numeric = Number(data.amount);
    resultAmount.textContent = Number.isFinite(numeric)
      ? numeric.toLocaleString(undefined, { maximumFractionDigits: 2 })
      : String(data.amount);
  }
}

async function extractText(text) {
  const controller = new AbortController();
  const timeoutId = setTimeout(() => controller.abort(), 30000);

  try {
    const response = await fetch(`${getApiBase()}/api/extract`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ text }),
      signal: controller.signal,
    });

    let payload = null;
    try {
      payload = await response.json();
    } catch (e) {
      // ignore JSON parse errors; handled below
    }

    if (!response.ok) {
      const detail =
        (payload && (payload.detail || payload.message)) ||
        `Request failed with status ${response.status}.`;
      throw new Error(detail);
    }

    return payload;
  } catch (error) {
    if (error.name === "AbortError") {
      throw new Error("The request timed out. Please try again.");
    }
    if (error instanceof TypeError) {
      // Common when backend is not running or CORS/network issue
      throw new Error("Could not reach the backend. Make sure the API server is running on http://127.0.0.1:8000.");
    }
    throw error;
  } finally {
    clearTimeout(timeoutId);
  }
}

form.addEventListener("submit", async function (event) {
  event.preventDefault();

  const text = inputText.value.trim();
  if (!text) {
    setStatus("Please enter some text to extract.", "error");
    resetResults();
    inputText.focus();
    return;
  }

  // Prevent duplicate submissions while processing
  if (submitButton.disabled) return;

  setLoading(true);
  setStatus("Extracting information...", "loading");
  resetResults();

  try {
    const data = await extractText(text);
    renderResult(data);
    setStatus("Extraction completed successfully.", "success");
  } catch (error) {
    resetResults();
    setStatus(error.message || "Something went wrong while extracting information.", "error");
  } finally {
    setLoading(false);
  }
});
