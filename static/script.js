
/* ==========================================
   RESUMELY AI - FRONTEND JAVASCRIPT
========================================== */


/* DOM ELEMENTS */

const fileInput = document.getElementById("resumeFile");
const dropZone = document.getElementById("dropZone");
const browseBtn = document.getElementById("browseBtn");

const fileSelected = document.getElementById("fileSelected");
const analyzeForm = document.getElementById("analyzeForm");
const analyzeBtn = document.getElementById("analyzeBtn");
const buttonText = document.getElementById("buttonText");

const formError = document.getElementById("formError");

const loadingSection = document.getElementById("loadingSection");
const resultsSection = document.getElementById("resultsSection");

const resetBtn = document.getElementById("resetBtn");


/* ==========================================
   1. FILE UPLOAD
========================================== */

function validateFile(file) {

    if (!file) return false;

    const isPDF =
        file.type === "application/pdf" ||
        file.name.toLowerCase().endsWith(".pdf");

    if (!isPDF) {
        showError("Only PDF files are allowed.");
        return false;
    }

    if (file.size === 0) {
        showError("The selected file is empty.");
        return false;
    }

    if (file.size > 5 * 1024 * 1024) {
        showError("File size must be below 5 MB.");
        return false;
    }

    return true;
}


function showError(message) {

    formError.textContent = message;
}


function clearError() {

    formError.textContent = "";
}


function displayFile(file) {

    if (!validateFile(file)) {
        fileInput.value = "";
        fileSelected.textContent = "";
        return;
    }

    clearError();

    const size = (file.size / 1024 / 1024).toFixed(2);

    fileSelected.textContent =
        `✓ ${file.name} · ${size} MB`;
}


/* Browse Files */

browseBtn.addEventListener("click", () => {

    fileInput.click();

});


/* File Selection */

fileInput.addEventListener("change", () => {

    const file = fileInput.files[0];

    if (file) {
        displayFile(file);
    }

});


/* ==========================================
   2. DRAG AND DROP
========================================== */

["dragenter", "dragover"].forEach(event => {

    dropZone.addEventListener(event, e => {

        e.preventDefault();

        dropZone.classList.add("dragover");

    });

});


["dragleave", "drop"].forEach(event => {

    dropZone.addEventListener(event, e => {

        e.preventDefault();

        dropZone.classList.remove("dragover");

    });

});


dropZone.addEventListener("drop", e => {

    const file = e.dataTransfer.files[0];

    if (!file) return;

    const transfer = new DataTransfer();

    transfer.items.add(file);

    fileInput.files = transfer.files;

    displayFile(file);

});


/* ==========================================
   3. LOADING STATE
========================================== */

function showLoading() {

    loadingSection.classList.remove("hidden");

    resultsSection.classList.add("hidden");

    analyzeBtn.disabled = true;

    buttonText.textContent = "Analyzing your resume...";

    loadingSection.scrollIntoView({
        behavior: "smooth",
        block: "center"
    });

}


function hideLoading() {

    loadingSection.classList.add("hidden");

    analyzeBtn.disabled = false;

    buttonText.textContent = "Analyze my resume";

}


/* ==========================================
   4. ANALYSIS FORM SUBMISSION
========================================== */

analyzeForm.addEventListener("submit", async e => {

    e.preventDefault();

    clearError();

    const file = fileInput.files[0];

    if (!file) {

        showError("Please upload your resume first.");

        return;
    }

    if (!validateFile(file)) return;


    const formData = new FormData();

    formData.append("resume", file);


    showLoading();


    try {

        /*
          Flask API endpoint:
          POST /api/analyze

          Expected response:
          {
              "score": 85,
              "feedback": "Good resume",
              "strengths": [],
              "weaknesses": [],
              "skills": [],
              "suggestions": []
          }
        */

        const response = await fetch("/api/analyze", {

            method: "POST",

            body: formData

        });


        const data = await response.json();


        if (!response.ok) {

            throw new Error(
                data.error || "Resume analysis failed."
            );

        }


        displayResults(data);


    } catch (error) {

        showError(
            error.message || "Something went wrong."
        );

    } finally {

        hideLoading();

    }

});


/* ==========================================
   5. SAFE DATA FORMATTING
========================================== */

function getText(item) {

    if (typeof item === "string") {
        return item;
    }

    if (item && typeof item === "object") {

        return item.description ||
               item.text ||
               item.name ||
               item.title ||
               "";

    }

    return "";

}


/* ==========================================
   6. DISPLAY RESULTS
========================================== */

function displayResults(data) {

    const score = Number(
        data.score ?? data.ats_score ?? data.overall_score
    );

    if (!Number.isFinite(score) || score < 0 || score > 100) {

        throw new Error("Invalid analysis score received.");

    }


    const strengths = Array.isArray(data.strengths)
        ? data.strengths : [];

    const weaknesses = Array.isArray(data.weaknesses)
        ? data.weaknesses : [];

    const suggestions = Array.isArray(data.suggestions)
        ? data.suggestions : [];

    const skills = Array.isArray(data.skills)
        ? data.skills : [];


    /* Score */

    document.getElementById("scoreValue").innerHTML =
        `${score}<small>/100</small>`;

    document.getElementById("circleScore").textContent =
        score;

    document.getElementById("scoreCircle").style.background =
        `conic-gradient(#b8f36b ${score * 3.6}deg, #385045 0deg)`;


    document.getElementById("scoreFeedback").textContent =
        data.feedback || "Your resume analysis is complete.";


    /* Counts */

    document.getElementById("strengthCount").textContent =
        strengths.length;

    document.getElementById("weaknessCount").textContent =
        weaknesses.length;

    document.getElementById("suggestionCount").textContent =
        suggestions.length;


    /* Skills */

    const skillsContainer =
        document.getElementById("skillsList");

    skillsContainer.replaceChildren();

    if (skills.length) {

        skills.forEach(skill => {

            const tag = document.createElement("span");

            tag.className = "skill-tag";

            tag.textContent = getText(skill);

            if (tag.textContent) {
                skillsContainer.appendChild(tag);
            }

        });

    } else {

        skillsContainer.textContent =
            "No skills identified.";

    }


    /* Strengths */

    renderFeedback(
        "strengthsList",
        strengths,
        "No strengths identified."
    );


    /* Weaknesses */

    renderFeedback(
        "weaknessesList",
        weaknesses,
        "No improvement areas identified."
    );


    /* Suggestions */

    renderFeedback(
        "suggestionsList",
        suggestions,
        "No recommendations available."
    );


    /* Show Results */

    resultsSection.classList.remove("hidden");

    resultsSection.scrollIntoView({

        behavior: "smooth",

        block: "start"

    });

}


/* ==========================================
   7. FEEDBACK RENDERING
========================================== */

function renderFeedback(elementId, items, emptyMessage) {

    const container =
        document.getElementById(elementId);

    container.replaceChildren();


    if (!items.length) {

        const empty = document.createElement("p");

        empty.className = "feedback-item";

        empty.textContent = emptyMessage;

        container.appendChild(empty);

        return;

    }


    items.forEach(item => {

        const card = document.createElement("div");

        card.className = "feedback-item";


        if (item && typeof item === "object") {

            const title = document.createElement("strong");

            title.textContent =
                item.title || item.name || "Insight";

            const description = document.createElement("span");

            description.textContent =
                item.description || item.text || "";

            card.append(title, description);

        } else {

            card.textContent = getText(item);

        }


        container.appendChild(card);

    });

}


/* ==========================================
   8. RESET ANALYSIS
========================================== */

resetBtn.addEventListener("click", () => {

    analyzeForm.reset();

    fileSelected.textContent = "";

    clearError();

    resultsSection.classList.add("hidden");

    loadingSection.classList.add("hidden");

    buttonText.textContent = "Analyze my resume";

    analyzeBtn.disabled = false;

    window.scrollTo({

        top: 0,

        behavior: "smooth"

    });

});


/* ==========================================
   RESUMELY AI - END
========================================== */
