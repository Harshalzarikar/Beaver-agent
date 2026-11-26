import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import toast from 'react-hot-toast';
import { useAuth } from '../contexts/AuthContext';
import styles from './AuthPage.module.css';

export default function AuthPage() {
  const { signIn } = useAuth();
  const navigate = useNavigate();

  const [name, setName] = useState('');
  const [apiKey, setApiKey] = useState('');
  const [loading, setLoading] = useState(false);
  const [showKey, setShowKey] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setLoading(true);
    try {
      await signIn(name, apiKey);
      navigate('/dashboard');
    } catch (err) {
      toast.error(err.message || 'Could not open the workspace.');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={styles.page}>
      <div className={styles.bg} />
      <div className={styles.bgGlow} />

      <Link to="/" className={styles.backLink}>
        ← Beaver Agent
      </Link>

      <motion.div
        className={styles.card}
        initial={{ opacity: 0, y: 30 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
      >
        <div className={styles.cardHeader}>
          <div className={styles.logo}>🦫</div>
          <h1 className={styles.title}>Open the workspace</h1>
          <p className={styles.sub}>
            This app talks to your own API. If the server has <code>API_KEY</code> set,
            paste that key. Leave it blank when the server is running with <code>DEBUG=true</code>.
          </p>
        </div>

        <form className={styles.form} onSubmit={handleSubmit}>
          <div className={styles.field}>
            <label className={styles.label}>Your name</label>
            <input
              className={styles.input}
              type="text"
              placeholder="Local user"
              value={name}
              onChange={e => setName(e.target.value)}
              autoComplete="name"
            />
          </div>

          <div className={styles.field}>
            <label className={styles.label}>API key</label>
            <div className={styles.inputWrap}>
              <input
                className={styles.input}
                type={showKey ? 'text' : 'password'}
                placeholder="Optional in local debug mode"
                value={apiKey}
                onChange={e => setApiKey(e.target.value)}
                autoComplete="off"
              />
              <button
                type="button"
                className={styles.showPass}
                onClick={() => setShowKey(p => !p)}
                tabIndex={-1}
              >
                {showKey ? '🙈' : '👁️'}
              </button>
            </div>
          </div>

          <button className={styles.submitBtn} type="submit" disabled={loading}>
            {loading ? <span className={styles.spinner} /> : null}
            Continue
          </button>
        </form>
      </motion.div>
    </div>
  );
}
