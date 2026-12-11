TachGuard is an AI-powered cybersecurity web application that helps students, small businesses and everyday internet users check whether links, files, folders and emails are safe before opening them. Phishing and malware are among the most common ways people get compromised, yet most users have no quick way to verify what they receive.

The system uses a React JS frontend and a Django backend. On the Scan page, users submit a URL, a file, a zipped folder or a full email with its attachments. The backend reads document text, detects file types, and analyses the content using a machine learning model together with a Groq-hosted OpenAI model.

Each scan returns a verdict of Phishing, Suspicious or Safe, with a confidence percentage and a plain-language explanation of why. Users see the exact red flags, such as a mismatched sender domain, urgent language or a risky file type, so they learn to spot threats themselves instead of just trusting a label.

I am also planning to build a browser extension of TachGuard, so users can scan the page or link they are on with a single click, without copying and pasting it into the website. The extension will use the same Django backend and detection engine, giving consistent results across both.

TachGuard combines web development, machine learning and cybersecurity to make security awareness simple and accessible to everyone.
