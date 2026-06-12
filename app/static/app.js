const form = document.getElementById("cover-letter-form");
const submitBtn = document.getElementById("submit-btn");
const btnText = submitBtn.querySelector(".btn-text");
const btnLoading = submitBtn.querySelector(".btn-loading");
const results = document.getElementById("results");
const dropzone = document.getElementById("dropzone");
const fileInput = document.getElementById("resume");
const fileName = document.getElementById("file-name");
const toast = document.getElementById("toast");

["dragenter", "dragover"].forEach((e) => {
  dropzone.addEventListener(e, (ev) => {
    ev.preventDefault();
    dropzone.classList.add("dragover");
  });
});

["dragleave", "drop"].forEach((e) => {
  dropzone.addEventListener(e, () => dropzone.classList.remove("dragover"));
});

dropzone.addEventListener("drop", (e) => {
  e.preventDefault();
  if (e.dataTransfer.files.length) {
    fileInput.files = e.dataTransfer.files;
    showFileName(e.dataTransfer.files[0].name);
  }
});

fileInput.addEventListener("change", () => {
  if (fileInput.files[0]) showFileName(fileInput.files[0].name);
});

function showFileName(name) {
  fileName.textContent = `Selected: ${name}`;
}

function showToast(msg) {
  toast.textContent = msg;
  toast.hidden = false;
  setTimeout(() => { toast.hidden = true; }, 5000);
}

function fillList(id, items) {
  const el = document.getElementById(id);
  el.innerHTML = "";
  (items || []).forEach((item) => {
    const li = document.createElement("li");
    li.textContent = item;
    el.appendChild(li);
  });
}

form.addEventListener("submit", async (e) => {
  e.preventDefault();

  const jobUrl = document.getElementById("job_url").value.trim();
  const jobText = document.getElementById("job_text").value.trim();
  if (!jobUrl && !jobText) {
    showToast("Please provide a job URL or paste the job description.");
    return;
  }

  const formData = new FormData(form);
  submitBtn.disabled = true;
  btnText.hidden = true;
  btnLoading.hidden = false;
  results.hidden = true;

  try {
    const res = await fetch("/api/cover-letter", { method: "POST", body: formData });
    const data = await res.json();

    if (!res.ok) {
      throw new Error(data.detail || "Request failed");
    }

    document.getElementById("score-value").textContent = data.match_score;
    document.getElementById("result-title").textContent = data.job_title || "Cover Letter";
    document.getElementById("result-company").textContent = data.company_name
      ? `at ${data.company_name}`
      : "";
    document.getElementById("result-summary").textContent = data.summary;
    document.getElementById("dl-docx").href = data.downloads.docx;
    document.getElementById("dl-pdf").href = data.downloads.pdf;

    const preview = [
      data.salutation,
      "",
      data.cover_letter_body,
      "",
      data.closing,
      data.candidate_name || "",
    ].join("\n");
    document.getElementById("letter-preview").textContent = preview;

    fillList("qualifications-list", data.key_qualifications);
    fillList("talking-points-list", data.talking_points);
    fillList("tips-list", data.customization_tips);

    results.hidden = false;
    results.scrollIntoView({ behavior: "smooth", block: "start" });
  } catch (err) {
    showToast(err.message || "Something went wrong. Please try again.");
  } finally {
    submitBtn.disabled = false;
    btnText.hidden = false;
    btnLoading.hidden = true;
  }
});
