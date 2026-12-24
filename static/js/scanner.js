/**
 * VERIJOB AI — Interactive Multi-Modal Job Scanner (Text, EasyOCR Image, SSRF-Safe URL)
 */
(function () {
  "use strict";

  document.addEventListener("DOMContentLoaded", () => {
    const csrfToken = window.VeriJob ? window.VeriJob.getCsrfToken() : "";
    const tabButtons = document.querySelectorAll("[data-scanner-tab]");
    const panels = {
      text: document.getElementById("tab-text"),
      image: document.getElementById("tab-image"),
      url: document.getElementById("tab-url"),
    };

    function activateTab(tabName) {
      tabButtons.forEach((b) => {
        b.classList.toggle("active", b.dataset.scannerTab === tabName);
      });
      Object.entries(panels).forEach(([key, panel]) => {
        if (panel) panel.classList.toggle("hidden", key !== tabName);
      });
    }

    tabButtons.forEach((btn) => {
      btn.addEventListener("click", () => activateTab(btn.dataset.scannerTab));
    });

    // Quick sample buttons for live demonstrations
    const btnSampleFraud = document.getElementById("btnSampleFraud");
    const btnSampleLegit = document.getElementById("btnSampleLegit");

    function loadFraudSample() {
      activateTab("text");
      document.getElementById("textInputMode").value = "text";
      document.getElementById("jobTitle").value = "Urgent WFH Data Entry Operator (Direct Joining)";
      document.getElementById("companyName").value = "GlobalApex Staffing Solutions";
      document.getElementById("salaryText").value = "Rs. 45,000 per week (No Experience)";
      document.getElementById("recruiterContact").value = "hr.globalapex.careers@gmail.com / WhatsApp +91-9800112233";
      document.getElementById("sourceUrlText").value = "http://bit.ly/fast-hire-portal";
      document.getElementById("descriptionText").value =
        "100% job guarantee with ZERO interview! HURRY only 4 seats remaining!!! " +
        "Selected candidates receive a spot offer letter today after paying a refundable security deposit and registration fee of Rs. 1,499 via UPI / GPay. " +
        "Send your scanned Aadhaar card, PAN card, and bank account details immediately on WhatsApp to confirm portal activation.";
    }

    function loadLegitSample() {
      activateTab("text");
      document.getElementById("textInputMode").value = "text";
      document.getElementById("jobTitle").value = "Junior Python Backend Engineer";
      document.getElementById("companyName").value = "StackGrid Analytics Pvt. Ltd.";
      document.getElementById("salaryText").value = "INR 6.5 - 8.5 LPA";
      document.getElementById("recruiterContact").value = "careers@stackgrid.io";
      document.getElementById("sourceUrlText").value = "https://stackgrid.io/careers/python-backend";
      document.getElementById("descriptionText").value =
        "We are seeking a Junior Python Developer with 0-2 years of experience building REST APIs using Flask or FastAPI, optimizing MySQL queries, and writing pytest suites. " +
        "Our hiring process includes an online coding test, two technical interviews, and an HR conversation. " +
        "Official offers are shared exclusively via stackgrid.io emails. We never charge applicants any registration fee or deposit at any stage.";
    }

    if (btnSampleFraud) btnSampleFraud.addEventListener("click", loadFraudSample);
    if (btnSampleLegit) btnSampleLegit.addEventListener("click", loadLegitSample);

    const urlParams = new URLSearchParams(window.location.search);
    if (urlParams.get("demo") === "fraud") {
      loadFraudSample();
    } else if (urlParams.get("demo") === "legit") {
      loadLegitSample();
    }

    // Text Scan AJAX submission with loading indicator
    const textForm = document.getElementById("textScanForm");
    const textBtn = document.getElementById("btnRunTextScan");
    const textStatus = document.getElementById("textScanStatus");
    if (textForm) {
      textForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        if (textBtn) {
          textBtn.disabled = true;
          textBtn.innerHTML = '<span class="spinner"></span><span>Analyzing Patterns...</span>';
        }
        if (textStatus) textStatus.textContent = "Evaluating ML model + 12 fraud rules...";

        try {
          const payload = {
            csrf_token: csrfToken,
            input_mode: document.getElementById("textInputMode").value || "text",
            job_title: document.getElementById("jobTitle").value,
            company_name: document.getElementById("companyName").value,
            salary_text: document.getElementById("salaryText").value,
            recruiter_contact: document.getElementById("recruiterContact").value,
            source_url: document.getElementById("sourceUrlText").value,
            description_text: document.getElementById("descriptionText").value,
            image_filename: document.getElementById("textImageFilename").value,
            extracted_text: document.getElementById("textRawExtracted").value,
            ocr_confidence: document.getElementById("textOcrConfidence").value,
          };

          const resp = await fetch(textForm.action, {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": csrfToken,
              "X-Requested-With": "fetch",
            },
            body: JSON.stringify(payload),
          });
          const data = await resp.json();
          if (!resp.ok) {
            throw new Error(data.error || "Analysis failed.");
          }
          window.location.href = data.redirect_url;
        } catch (err) {
          if (textStatus) textStatus.textContent = err.message;
          if (textBtn) {
            textBtn.disabled = false;
            textBtn.textContent = "Run AI Fraud Analysis";
          }
        }
      });
    }

    // Mode B: Image Drag/Drop & EasyOCR Extraction
    const dropZone = document.getElementById("ocrDropZone");
    const fileInput = document.getElementById("ocrFileInput");
    const fileLabel = document.getElementById("ocrFileName");
    const btnExtract = document.getElementById("btnExtractOcr");
    const ocrStatus = document.getElementById("ocrStatusLabel");
    const ocrEditorWrap = document.getElementById("ocrEditorWrap");
    let latestOcrFilename = "";
    let latestOcrConfidence = "";

    function setChosenFile(file) {
      if (!file) return;
      if (fileLabel) fileLabel.textContent = `Selected: ${file.name} (${Math.round(file.size / 1024)} KB)`;
    }

    if (dropZone && fileInput) {
      dropZone.addEventListener("click", () => fileInput.click());
      fileInput.addEventListener("change", () => setChosenFile(fileInput.files[0]));
      dropZone.addEventListener("dragover", (e) => {
        e.preventDefault();
        dropZone.classList.add("dragover");
      });
      dropZone.addEventListener("dragleave", () => dropZone.classList.remove("dragover"));
      dropZone.addEventListener("drop", (e) => {
        e.preventDefault();
        dropZone.classList.remove("dragover");
        if (e.dataTransfer.files && e.dataTransfer.files[0]) {
          fileInput.files = e.dataTransfer.files;
          setChosenFile(e.dataTransfer.files[0]);
        }
      });
    }

    if (btnExtract) {
      btnExtract.addEventListener("click", async () => {
        if (!fileInput || !fileInput.files || !fileInput.files[0]) {
          if (ocrStatus) ocrStatus.textContent = "Please choose an image file first.";
          return;
        }
        btnExtract.disabled = true;
        btnExtract.innerHTML = '<span class="spinner"></span><span>Running EasyOCR...</span>';
        if (ocrStatus) ocrStatus.textContent = "Extracting poster text with EasyOCR (first run loads weights)...";

        const fd = new FormData();
        fd.append("csrf_token", csrfToken);
        fd.append("image", fileInput.files[0]);

        try {
          const resp = await fetch("/analyze-image", {
            method: "POST",
            headers: { "X-CSRF-Token": csrfToken, "X-Requested-With": "fetch" },
            body: fd,
          });
          const data = await resp.json();
          if (!resp.ok) {
            throw new Error(data.error || "Image OCR upload failed.");
          }

          latestOcrFilename = data.image_filename || "";
          latestOcrConfidence = data.confidence != null ? String(data.confidence) : "";

          if (ocrStatus) ocrStatus.textContent = data.message || "OCR complete.";
          if (ocrEditorWrap) ocrEditorWrap.classList.remove("hidden");

          const badge = document.getElementById("ocrConfidenceBadge");
          if (badge) {
            badge.textContent = data.confidence != null ? `Confidence: ${data.confidence}%` : `Status: ${data.status}`;
          }

          const hints = data.hints || {};
          document.getElementById("ocrJobTitle").value = hints.job_title || "";
          document.getElementById("ocrCompanyName").value = hints.company_name || "";
          document.getElementById("ocrSalary").value = hints.salary_text || "";
          document.getElementById("ocrContact").value = hints.recruiter_contact || "";
          document.getElementById("ocrExtractedTextarea").value = data.extracted_text || "";
        } catch (err) {
          if (ocrStatus) ocrStatus.textContent = err.message;
        } finally {
          btnExtract.disabled = false;
          btnExtract.textContent = "Extract Text via EasyOCR";
        }
      });
    }

    const btnSubmitOcr = document.getElementById("btnSubmitOcrToScan");
    if (btnSubmitOcr) {
      btnSubmitOcr.addEventListener("click", async () => {
        const desc = document.getElementById("ocrExtractedTextarea").value.trim();
        const title = document.getElementById("ocrJobTitle").value.trim() || "Job Advertisement Image Scan";
        if (desc.length < 15) {
          if (ocrStatus) ocrStatus.textContent = "Please ensure extracted/edited text has at least 15 characters.";
          return;
        }
        btnSubmitOcr.disabled = true;
        btnSubmitOcr.innerHTML = '<span class="spinner"></span><span>Analyzing...</span>';

        try {
          const resp = await fetch("/analyze-job", {
            method: "POST",
            headers: {
              "Content-Type": "application/json",
              "X-CSRF-Token": csrfToken,
              "X-Requested-With": "fetch",
            },
            body: JSON.stringify({
              csrf_token: csrfToken,
              input_mode: "image",
              job_title: title,
              company_name: document.getElementById("ocrCompanyName").value.trim(),
              salary_text: document.getElementById("ocrSalary").value.trim(),
              recruiter_contact: document.getElementById("ocrContact").value.trim(),
              description_text: desc,
              image_filename: latestOcrFilename,
              extracted_text: desc,
              ocr_confidence: latestOcrConfidence,
            }),
          });
          const data = await resp.json();
          if (!resp.ok) throw new Error(data.error || "Analysis error");
          window.location.href = data.redirect_url;
        } catch (err) {
          if (ocrStatus) ocrStatus.textContent = err.message;
          btnSubmitOcr.disabled = false;
          btnSubmitOcr.textContent = "Analyze Extracted Job Details";
        }
      });
    }

    // Mode C: URL Verification Submit State
    const urlForm = document.getElementById("urlScanForm");
    const urlBtn = document.getElementById("btnRunUrlScan");
    const urlHint = document.getElementById("urlStatusHint");
    if (urlForm) {
      urlForm.addEventListener("submit", () => {
        if (urlBtn) {
          urlBtn.disabled = true;
          urlBtn.innerHTML = '<span class="spinner"></span><span>Inspecting Domain...</span>';
        }
        if (urlHint) urlHint.textContent = "Validating DNS, blocking private routes, and inspecting safe page metadata...";
      });
    }
  });
})();
