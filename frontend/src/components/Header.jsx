import { MapPin, Sun } from "lucide-react";

function Header() {
  return (
    <header className="header">
      <div className="brand">
        <span>ROUT</span>
        <span className="brand-accent">IQ</span>
      </div>

      <span className="tagline">
        Safer routes. Smarter choices.
      </span>

      <div className="header-actions">
        <div className="location">
          <MapPin size={18} />
          <span>Chennai</span>
        </div>

        <button
          className="icon-button"
          type="button"
        >
          <Sun size={19} />
        </button>

        <div className="profile">
          R
        </div>
      </div>
    </header>
  );
}

export default Header;