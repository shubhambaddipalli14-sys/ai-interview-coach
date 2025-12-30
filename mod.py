import google.generativeai as genai

genai.configure(api_key="AIzaSyCE-yPiAXS0rXRFPqApm2aaU8aB3VO3AOU")

models = genai.list_models()
for m in models:
    print(m.name)
