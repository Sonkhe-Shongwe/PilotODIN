import {useId, useState, useSyncExternalStore} from 'react';
import {Monitor, Moon, Sun} from 'lucide-react';
import {currentTheme, setTheme, subscribeToTheme, type ThemePreference} from './appearance';

const options = [
  {value: 'system', text: 'System', icon: Monitor},
  {value: 'light', text: 'Light', icon: Sun},
  {value: 'dark', text: 'Dark', icon: Moon},
] as const;

export function AppearanceSettings() {
  const title = useId();
  const theme = useSyncExternalStore(subscribeToTheme, currentTheme);
  const [temporary, setTemporary] = useState(false);
  const changeTheme = (value: ThemePreference) => setTemporary(!setTheme(value));

  return <section className="panel ai-settings-panel po-appearance" aria-labelledby={title}>
    <div className="po-appearance-copy">
      <h2 id={title}>Appearance</h2>
      <p>System follows your Windows or browser colour preference.</p>
    </div>
    <fieldset className="po-theme-options">
      <legend className="po-visually-hidden">Colour theme</legend>
      {options.map(({value, text, icon: Icon}) => <label key={value}>
        <input type="radio" name={title} value={value} checked={theme === value} onChange={() => changeTheme(value)}/>
        <span><Icon size={16} aria-hidden="true"/>{text}</span>
      </label>)}
    </fieldset>
    {temporary && <p className="po-appearance-note" role="status">Theme applied for this session. The preference could not be saved.</p>}
  </section>;
}
