import streamlit as st
import google.generativeai as genai
import pandas as pd
import tempfile
import os
import time

# --- Page Configuration ---
st.set_page_config(
    page_title="EMIRATES FOR IND. CITIES CO. Auditor",
    page_icon="🛡️",
    layout="wide",
    initial_sidebar_state="expanded"
)

# --- Custom Styling ---
st.markdown("""
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;600;700&display=swap');
   
    html, body, [class*="css"] {
        font-family: 'Inter', sans-serif;
    }
   
    /* Force sidebar text visibility for all widgets and labels */
    [data-testid="stSidebar"] [data-testid="stWidgetLabel"] p,
    [data-testid="stSidebar"] .stMarkdown p,
    [data-testid="stSidebar"] label,
    [data-testid="stSidebar"] span,
    [data-testid="stSidebar"] h1,
    [data-testid="stSidebar"] h2,
    [data-testid="stSidebar"] h3 {
        color: #0f172a !important;
        font-weight: 600 !important;
    }
   
    /* Specific fix for the toggle/checkbox text */
    [data-testid="stSidebar"] .stCheckbox p,
    [data-testid="stSidebar"] .stToggle p {
        color: #0f172a !important;
    }
   
    /* Make the sidebar slightly more professional */
    [data-testid="stSidebar"] {
        background-color: #f8fafc !important;
        border-right: 2px solid #e2e8f0;
    }
   
    .stButton>button {
        width: 100%;
        border-radius: 12px;
        height: 3.4em;
        background: linear-gradient(135deg, #0066cc 0%, #004488 100%);
        color: white;
        font-weight: 600;
        border: none;
        transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
    }
   
    .stButton>button:hover {
        background: linear-gradient(135deg, #0052a3 0%, #003366 100%);
        box-shadow: 0 8px 24px rgba(0,102,204,0.3);
        transform: translateY(-1px);
    }
   
    .status-card {
        padding: 24px;
        border-radius: 16px;
        background: white;
        border-left: 6px solid #0066cc;
        margin-bottom: 24px;
        box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.1);
    }
   
    .result-header {
        color: #0f172a;
        font-size: 1.25rem;
        font-weight: 700;
        margin-top: 2.5rem;
        border-bottom: 3px solid #3b82f6;
        padding-bottom: 0.75rem;
        letter-spacing: -0.01em;
    }
</style>
""", unsafe_allow_html=True)

# --- Prompts (Preserved from original) ---
PROMPT_AUDIT = """
You are an expert auditor. Your task is to thoroughly analyze the attached PDF files, focusing on verifying any calculations and scrutinizing specific details mentioned within the documents. You will then compile a comprehensive summary of your findings, highlighting any discrepancies or key observations.

# Step by Step instructions
1. Review the attached document.
2. Verify any calculations mentioned and scrutinize specific details (Check if the cheque's information: cheque numbers, date bank, amount per cheque & total amount, Name of receipt, rent year and duration is as exactly mentioned in the cheque receipt voucher and tax invoice).
3. Note any discrepancies or key observations.
4. Make sure the last payment before at least one month of contract end.
5. Compile a comprehensive summary of all findings, including verified calculations, scrutinized details, and highlighted discrepancies.
"""

PROMPT_INVOICE = """
You are an expert data extraction and structuring agent, highly skilled at parsing multi-page PDF invoice documents. Your task is to accurately extract the invoice date, invoice number, vendor name, vendor Tax/Vat ID, sub total, tax/Vat total, total invoice, and description of invoice from each page of the attached document, treating each page as a separate invoice.

Notes:
- "Emirates For Ind Cities Co" is NOT a vendor name in any bills.
- The Tax/Vat ID "100322614700003" is NOT a Tax/Vat ID for any vendor.
- For Sharjah Electricity & Water Authority invoices, the tax amount in the invoice in the upper left hand can be found after "VAT".

FORMAT REQUIREMENT:
Output the extracted data strictly in CSV format with the following headers:
Invoice Date,Invoice Number,Vendor Name,Vendor Tax/Vat ID,Sub Total,Tax/Vat Total,Total Invoice,Description of Invoice

Do NOT output any delimiters like ```csv, just the raw CSV output. Generate one row per page if multiple pages are present in the invoice.
"""

PROMPT_TENANT = """
I am submitting a request for a comprehensive financial analysis of a new tenant application based on the attached bank statements and business quotations.

The primary goal of this analysis is to evaluate the applicant's financial stability and their ability to meet the rental obligations for a warehouse unit.

Please analyze the attached document and provide a report that includes the following:

1. Bank Statement Review: Assess the cash flow, identify recurring income and expenses, and look for any signs of financial distress, such as frequent overdrafts or low balances.
2. Quotation Verification: Cross-reference the quotations with the bank statement activity to confirm that the reported business transactions align with the financial records.
3. Overall Financial Health: Provide a clear summary of the applicant's financial position and their capacity to comfortably afford the proposed rent.
4. Recommendation: Offer a recommendation to "Accept," "Conditional Accept," or "Decline" the application, with a clear explanation of the reasoning.
5. Red Flags: Highlight any inconsistencies, potential risks, or concerning patterns identified across the documents.
"""

# --- App Logic ---
col_logo, col_title = st.columns([1, 5])
with col_logo:
    if os.path.exists("logo.jpg"):
        st.image("logo.jpg", use_container_width=True)
    elif os.path.exists("logo.png"):
        st.image("logo.png", use_container_width=True)
with col_title:
    st.title("EMIRATES FOR IND. CITIES CO. Auditor")
    st.markdown("### Professional AI-Powered Document Scrutiny")

with st.sidebar:
    st.header("⚙️ Configuration")
    api_key = st.text_input("Gemini API Key:", type="password", placeholder="Enter your key...")
   
    # Model IDs organized by reliability (Flash is most widely available)
    model_options = [
        "gemini-1.5-flash",
        "gemini-1.5-pro",
        "gemini-1.5-flash-latest",
        "gemini-pro"
    ]
   
    selected_model_id = st.selectbox(
        "Select Model",
        model_options,
        index=0, # Flash is now the default for maximum stability
        help="Pro is more capable; Flash is faster and more reliable for most API keys."
    )
   
    st.divider()
   
    # --- Debugging Mode ---
    debug_mode = st.toggle("Enable Debug Mode", help="Shows extra API details and model availability.")
   
    if debug_mode and api_key:
        if st.button("List Available Models"):
            try:
                genai.configure(api_key=api_key)
                models = genai.list_models()
                model_names = [m.name for m in models if 'generateContent' in m.supported_generation_methods]
                st.write("Models available to your key:")
                st.json(model_names)
            except Exception as e:
                st.error(f"Failed to list models: {e}")

col1, col2 = st.columns([2, 1])

with col1:
    analysis_mode = st.selectbox(
        "Analysis Mode",
        (
            "Auditing (Cheques, Receipts, Invoices)",
            "Data Extraction (Invoice to CSV/Sheets)",
            "Tenant Financial Analysis"
        )
    )

with col2:
    uploaded_files = st.file_uploader("Upload PDF Files", type="pdf", accept_multiple_files=True)

if not api_key:
    st.warning("🔑 Please enter your API Key in the sidebar to start.")
    st.stop()

if st.button("🚀 Start Analysis"):
    if uploaded_files:
        genai.configure(api_key=api_key)
       
        # Robust model initialization with fallback
        try:
            model = genai.GenerativeModel(selected_model_id)
        except Exception as e:
            st.error(f"Failed to initialize model {selected_model_id}: {e}")
            st.stop()

        for uploaded_file in uploaded_files:
            st.markdown(f"<div class='result-header'>Checking: {uploaded_file.name}</div>", unsafe_allow_html=True)
           
            with st.spinner(f"AI is scrutinizing {uploaded_file.name}..."):
                tmp_path = None
                uploaded_gemini_file = None
                try:
                    # Save to temp
                    with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp_file:
                        tmp_file.write(uploaded_file.getvalue())
                        tmp_path = tmp_file.name

                    if debug_mode: st.info(f"Uploading file to Gemini File API...")
                   
                    # Upload using standard File API method
                    uploaded_gemini_file = genai.upload_file(tmp_path, mime_type="application/pdf")
                   
                    # Wait for file to be processed by Gemini (important for larger files)
                    file_process_count = 0
                    while uploaded_gemini_file.state.name == "PROCESSING" and file_process_count < 10:
                        time.sleep(2)
                        uploaded_gemini_file = genai.get_file(uploaded_gemini_file.name)
                        file_process_count += 1
                   
                    if uploaded_gemini_file.state.name == "FAILED":
                        raise Exception("File processing failed on Gemini side.")

                    # Select Prompt
                    if analysis_mode == "Auditing (Cheques, Receipts, Invoices)":
                        prompt = PROMPT_AUDIT
                    elif analysis_mode == "Data Extraction (Invoice to CSV/Sheets)":
                        prompt = PROMPT_INVOICE
                    else:
                        prompt = PROMPT_TENANT

                    # Generate Content with multi-stage fallback for maximum key compatibility
                    response = None
                    # List of candidates to try if the primary fails
                    fallbacks = ["gemini-1.5-flash", "models/gemini-1.5-flash", "gemini-pro", "models/gemini-pro"]
                   
                    # Generate Content with dynamic fallback (auto-discovers available models for your specific key)
                    response = None
                    try:
                        response = model.generate_content([prompt, uploaded_gemini_file])
                    except Exception as e:
                        error_str = str(e).lower()
                        if "404" in error_str or "not found" in error_str:
                            try:
                                # Dynamically find every model this key is allowed to use
                                available_models = [m.name for m in genai.list_models() if "generateContent" in m.supported_generation_methods]
                                # Filter out the one that just failed and prioritize Flash/Pro
                                fallbacks = [f for f in available_models if f != selected_model_id]
                                fallbacks = sorted(fallbacks, key=lambda x: "flash" in x or "pro" in x, reverse=True)
                            except:
                                # Hardcoded emergency fallbacks if even listing models fails
                                fallbacks = ["models/gemini-1.5-flash", "gemini-1.5-pro", "gemini-pro"]
                           
                            for candidate in fallbacks:
                                try:
                                    st.info(f"🔄 Using dynamic fallback: '{candidate}'...")
                                    fallback_model = genai.GenerativeModel(candidate)
                                    response = fallback_model.generate_content([prompt, uploaded_gemini_file])
                                    if response: break
                                except:
                                    continue
                           
                            if not response:
                                raise Exception(f"None of the {len(available_models) if 'available_models' in locals() else 'possible'} models were accessible. Please verify your API Key.")
                        else:
                            raise e
                   
                    result_text = response.text.strip()
                   
                    if analysis_mode == "Data Extraction (Invoice to CSV/Sheets)":
                        # Clean CSV markdown
                        result_text = result_text.replace("```csv", "").replace("```", "").strip()
                       
                        st.code(result_text, language='csv')
                        st.download_button(
                            label="📥 Download Extracted CSV",
                            data=result_text,
                            file_name=f"{uploaded_file.name}_extracted.csv",
                            mime="text/csv",
                            key=f"dl_{uploaded_file.name}"
                        )
                    else:
                        st.markdown(result_text)
                       
                    st.success(f"✅ Analysis for {uploaded_file.name} complete")

                except Exception as e:
                    error_msg = str(e)
                    if "404" in error_msg:
                        st.error(f"❌ Error: Model '{selected_model_id}' was not found. Please try 'gemini-1.5-flash' or use the 'List Available Models' tool in the sidebar.")
                    else:
                        st.error(f"❌ An error occurred while processing {uploaded_file.name}: {e}")
                   
                    if debug_mode:
                        st.exception(e)
                finally:
                    if tmp_path and os.path.exists(tmp_path):
                        os.remove(tmp_path)
                    # Note: File deletion is optional but good practice
                    try:
                        if uploaded_gemini_file:
                            genai.delete_file(uploaded_gemini_file.name)
                    except:
                        pass
    else:
        st.info("📂 Please upload at least one PDF file first.")
