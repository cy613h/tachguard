const CONTACT_EMAIL = "binyanyadeborah770@gmail.com";
const LAST_UPDATED = "10 December 2026";

function Table({ head, rows }) {
  return (
    <div className="pp-table-wrap">
      <table className="pp-table">
        <thead>
          <tr>{head.map((h) => <th key={h}>{h}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map(([a, b]) => (
            <tr key={a}><th scope="row">{a}</th><td>{b}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function PrivacyBody() {
  return (
    <>
      <p className="pp-updated">Last updated {LAST_UPDATED}</p>
      <p className="pp-intro">
        This page explains what TachGuard AI keeps about you, why, and for how long. It covers
        scanning, creating an account, and downloading reports.
      </p>

      <aside className="pp-summary" aria-label="The short version">
        <h2>The short version</h2>
        <ul>
          <li>You don't need an account to scan. Your scans are private to your browser and are deleted after 30 days unless you add them to an account.</li>
          <li>You need an account only to download a report. We keep your email and name.</li>
          <li>Every download is logged.</li>
          <li>We don't sell your data, show ads, or use analytics or tracking cookies.</li>
        </ul>
      </aside>

      <h2>1. What we keep</h2>

      <h3>When you scan</h3>
      <p>This applies whether or not you have an account.</p>
      <Table
        head={["Scan type", "What we save"]}
        rows={[
          ["A web address (URL)", "The full address you entered, including anything after a “?”, and the result. We never visit the link. We check it from its text alone."],
          ["A file", "The file name, size, type and SHA-256 fingerprint, our findings, links found inside the file, and the names and types of files inside an archive. We do not keep the file itself."],
          ["An email", "The subject, the sender and reply-to addresses, the sender-verification results, attachment names, and links found in the email. We do not keep the email body or its attachments."],
          ["Every scan", "The verdict, risk score, confidence, the time, and a written explanation with its findings. The explanation is written by AI and can mention details from your item, such as a phrase from an email. It is saved with the result."],
        ]}
      />
      <p>
        Emails and files often contain other people's details, such as a sender's address. Please scan
        only material you are entitled to share.
      </p>

      <h3>When you create an account</h3>
      <Table
        head={["What", "Details"]}
        rows={[
          ["Your email address", "Used to sign you in and to link your scans and downloads to you."],
          ["Your password", "Stored only as a hash, a one-way scrambled form that cannot be turned back into your password. We can't see or recover it."],
          ["Account dates", "When you joined and when you last signed in."],
          ["Earlier scans", "Scans made in the same browser before you signed up or signed in are added to your account."],
        ]}
      />

      <h3>When you download a report</h3>
      <p>
        Each download adds one entry to a download log. We keep this log so there is a record of who
        downloaded what, and when.
      </p>
      <Table
        head={["What", "Details"]}
        rows={[
          ["Who", "Your account and your email address."],
          ["What", "The scan (its type, the address, file name or subject, the verdict and risk score), the format (PDF or JSON), the file name and the file size."],
          ["When", "The date and time of the download."],
          ["Not kept", "We don't keep a copy of the report. It is created when you click download. This log does not record your IP address or browser details."],
        ]}
      />
      <p>
        Like most web servers, the server that runs TachGuard may keep short-lived technical logs, such as
        IP addresses, for security and troubleshooting. These are separate from your account and
        download log.
      </p>

      <h2>2. Cookies</h2>
      <p>We use two cookies, and both are essential for the site to work.</p>
      <Table
        head={["Cookie", "What it does"]}
        rows={[
          ["sessionid", "Keeps you signed in, and links your scans to your browser so no one else can see them. Lasts up to 30 days."],
          ["csrftoken", "Protects the sign-in and download forms against forged requests. Lasts up to a year."],
        ]}
      />
      <p>We don't use advertising, analytics or tracking cookies.</p>

      <h2>3. What we send to our AI provider</h2>
      <p>
        To judge a scan, we send evidence to Groq, which runs the AI model we use. What is sent depends on
        what you scan:
      </p>
      <Table
        head={["Scan type", "Sent to the AI"]}
        rows={[
          ["A web address", "The address and our own findings about it."],
          ["A file", "The file name, type and size, our findings, links found in it, and text extracted from it (up to about 12,000 characters in total)."],
          ["An email", "The subject, sender, reply-to address, verification results, the first part of the body (up to 4,000 characters), links, and short text excerpts from attachments."],
        ]}
      />
      <p>
        We do not send your account email or password. Groq handles this data under its own terms and
        privacy policy, and as a company based in the United States it may process it outside your
        country. If the AI service can't be reached, we use our built-in checks only. Please don't scan
        anything you wouldn't be comfortable sharing with an outside AI service.
      </p>

      <h2>4. Who can see your data</h2>
      <ul>
        <li><strong>You.</strong> Scans are private to the browser or account that made them. Other visitors cannot see them.</li>
        <li><strong>TachGuard administrators.</strong> The people who run the service can access its database, including scans, accounts and the download log, to operate, secure and fix it.</li>
        <li><strong>Nobody else.</strong> We don't sell your data or share it for marketing. We may disclose data if the law requires it.</li>
      </ul>

      <h2>5. How long we keep it</h2>
      <Table
        head={["Data", "How long"]}
        rows={[
          ["Scans made without an account", "Deleted 30 days after the scan, unless they have been added to an account by then."],
          ["Scans in your account", "Until you delete them or your account is deleted."],
          ["Your account details", "Until your account is deleted."],
          ["The download log", "Deleted 12 months after the download. If your account is deleted, your email is erased from the log straight away, and the rest of the entry is deleted at the 12-month mark."],
          ["Sign-in sessions", "Up to 30 days."],
        ]}
      />
      <p>A scheduled clean-up job deletes data when its time is up.</p>

      <h2>6. Your choices</h2>
      <ul>
        <li><strong>Delete scans.</strong> On the History page you can delete scans one at a time or clear your whole history.</li>
        <li><strong>Downloads list.</strong> “Remove” on the Downloads page hides an entry from your list. The log entry itself is kept until its 12 months are up.</li>
        <li><strong>See, correct or delete your data, or close your account.</strong> Email us at <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a> from the address on your account.</li>
        <li><strong>Sign out.</strong> Use “Sign out” in the menu. This ends your session on that browser.</li>
      </ul>

      <h2>7. Changes to this policy</h2>
      <p>If we change what we keep or how long we keep it, we will update this page and the date at the top.</p>

      <h2>8. Contact</h2>
      <p>
        Questions about your data? Write to <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>.
      </p>
    </>
  );
}

export default PrivacyBody;