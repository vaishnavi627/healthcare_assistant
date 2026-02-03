import streamlit as st
import requests

# Page config
st.set_page_config(
    page_title="Healthcare Clinical Assistant",
    page_icon="🏥"
)

st.title("🏥 Healthcare Clinical Assistant (Non-Diagnostic)")
st.write("Ask questions about patient records or hospital policies.")

# Input from user
question = st.text_input(
    "Enter your question:",
    placeholder="e.g. What medication was given last visit?"
)

# Ask button
if st.button("Ask"):
    if question.strip() == "":
        st.warning("Please enter a question")
    else:
        try:
            response = requests.post(
                "http://127.0.0.1:8000/ask",
                params={"question": question}
            )

            if response.status_code == 200:
                answer = response.json().get("answer")
                st.success("Answer:")
                st.write(answer)
            else:
                st.error("Backend error. Please try again.")

        except Exception as e:
            st.error("FastAPI backend is not running.")
