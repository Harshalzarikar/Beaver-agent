import { useState } from 'react';
import { Link } from 'react-router-dom';
import toast from 'react-hot-toast';
import { useAuth } from '../contexts/AuthContext';
import styles from './SettingsPage.module.css';

function Section({ title, sub, children }) {
  return (
    <div className={styles.section}>
      <div className={styles.sectionHeader}>
        <h2 className={styles.sectionTitle}>{title}</h2>
        {sub && <p className={styles.sectionSub}>{sub}</p>}
      </div>
      {children}
    </div>
  );
}

function ApiKeyField({ label, envKey, value, onChange, placeholder }) {
  const [show, setShow] = useState(false);
  return (
    <div className={styles.keyField}>
      <label className={styles.keyLabel}>{label}</label>
      <div className={styles.keyEnv}>env: <code>{envKey}</code></div>
      <div className={styles.keyInputRow}>
        <input
          type={show ? 'text' : 'password'}
          className={styles.keyInput}
          value={value}
          onChange={e => onChange(e.target.value)}
          placeholder={placeholder || '••••••••••••••••'}
        />
        <button className={styles.keyToggle} onClick={() => setShow(s => !s)}>
          {show ? '🙈' : '👁️'}
        </button>
      </div>
    </div>
  );
}

export default function SettingsPage() {
  const { user, signOut, updateApiKey } = useAuth();
  const [apiKey, setApiKey] = useState(user?.apiKey || '');
  const [saving, setSaving] = useState(false);

  const handleSaveKeys = async () => {
    setSaving(true);
    updateApiKey(apiKey);
    toast.success('API key saved in this browser.');
    setSaving(false);
  };

  return (
    <div className={styles.layout}>
      {/* Sidebar */}
      <aside className={styles.sidebar}>
        <Link to="/" className={styles.sidebarLogo}>
          <span>🦫</span>
          <span>Beaver Agent</span>
        </Link>
        <nav className={styles.nav}>
          <Link to="/dashboard" className={styles.navItem}>📊 Dashboard</Link>
          <Link to="/app" className={styles.navItem}>📨 Email Processor</Link>
          <Link to="/settings" className={`${styles.navItem} ${styles.navActive}`}>⚙️ Settings</Link>
        </nav>
        <div className={styles.userSection}>
          <div className={styles.userAvatar}>
            {user?.name?.[0]?.toUpperCase() || '?'}
          </div>
          <div className={styles.userInfo}>
            <div className={styles.userName}>{user?.name || 'Local user'}</div>
            <div className={styles.userEmail}>{user?.apiKey ? 'API key set' : 'No API key'}</div>
          </div>
        </div>
      </aside>

      <main className={styles.main}>
        <div className={styles.header}>
          <h1 className={styles.pageTitle}>Settings</h1>
          <p className={styles.pageSub}>Workspace name and the API key sent to your server</p>
        </div>

        {/* Profile */}
        <Section title="Profile" sub="Your account information">
          <div className={styles.profileCard}>
            <div className={styles.profileAvatar}>
              {user?.name?.[0]?.toUpperCase() || '?'}
            </div>
            <div className={styles.profileInfo}>
              <div className={styles.profileName}>{user?.name || 'Local user'}</div>
              <div className={styles.profileEmail}>Stored only in this browser</div>
            </div>
          </div>
        </Section>

        {/* API Keys */}
        <Section
          title="Server API key"
          sub="Sent as X-API-Key. Model keys (Gemini, Groq, Tavily) stay in the server .env file."
        >
          <div className={styles.card}>
            <ApiKeyField
              label="API key"
              envKey="API_KEY"
              value={apiKey}
              onChange={setApiKey}
              placeholder="Leave blank if the server is in debug mode"
            />
            <div className={styles.saveRow}>
              <div className={styles.saveNote}>
                Saved in localStorage on this browser. It is not encrypted and it is not a model key.
              </div>
              <button className={styles.saveBtn} onClick={handleSaveKeys} disabled={saving}>
                {saving ? 'Saving…' : 'Save key'}
              </button>
            </div>
          </div>
        </Section>

        {/* Danger zone */}
        <Section title="Danger Zone">
          <div className={`${styles.card} ${styles.dangerCard}`}>
            <div className={styles.dangerRow}>
              <div>
                <div className={styles.dangerTitle}>Sign out of all devices</div>
                <div className={styles.dangerDesc}>Invalidates your current session.</div>
              </div>
              <button className={styles.dangerBtn} onClick={signOut}>Sign Out</button>
            </div>
            <div className={styles.planDivider} />
            <div className={styles.dangerRow}>
              <div>
                <div className={styles.dangerTitle}>Clear this browser</div>
                <div className={styles.dangerDesc}>Removes the saved name and API key from localStorage.</div>
              </div>
              <button
                className={`${styles.dangerBtn} ${styles.dangerBtnRed}`}
                onClick={signOut}
              >
                Clear
              </button>
            </div>
          </div>
        </Section>
      </main>
    </div>
  );
}
