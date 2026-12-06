import { Link } from "react-router-dom";
import Logo from "../Logo/Logo";
import "./About.css";

const steps = [
  { title: "Tell Nova about your business", text: "Fill in your services, prices and working hours, and upload your price list, FAQ or policies." },
  { title: "Add the chat to your site", text: "One line of code adds a chat button to your website. Or share a direct link in Instagram and WhatsApp." },
  { title: "Customers get answers 24/7", text: "Nova answers from your documents only, in the customer's language, and never makes up prices." },
  { title: "You get leads and bookings", text: "Nova collects phone numbers and books appointments. You see them in your dashboard and confirm." },
];

const stack = [
  { icon: "⚛️", name: "React", text: "Vite, React Router, Axios" },
  { icon: "🐍", name: "FastAPI", text: "Python REST API, JWT login" },
  { icon: "🤖", name: "Gemini", text: "Answers, function calling and embeddings" },
  { icon: "🗄️", name: "MySQL", text: "Businesses, knowledge base, chats, leads, bookings" },
];

export default function About() {
  return (
    <div className="About">
      <div className="container">
        <header className="hero">
          <Logo size={96} animated className="sparkle" />
          <h1>Nova</h1>
          <p>
            An AI assistant for your business. It answers your customers on your website
            day and night, collects leads and books appointments.
          </p>
          <div className="cta">
            <Link className="primary" to="/register">Create your assistant</Link>
            <Link className="secondary" to="/login">Log in</Link>
          </div>
        </header>

        <section>
          <h2>How it works</h2>
          <div className="steps">
            {steps.map((s, i) => (
              <div className="card step" key={s.title}>
                <span className="number">{i + 1}</span>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </div>
            ))}
          </div>
        </section>

        <section>
          <h2>Built with</h2>
          <div className="stack">
            {stack.map((t) => (
              <div className="card tech" key={t.name}>
                <span className="icon">{t.icon}</span>
                <div>
                  <h3>{t.name}</h3>
                  <p>{t.text}</p>
                </div>
              </div>
            ))}
          </div>
        </section>

        <section>
          <h2>The developer</h2>
          <div className="card developer">
            <div className="avatar">IB</div>
            <div>
              <h3>Ilya Borzyh</h3>
              <p className="role">Full Stack Developer</p>
              <a className="github" href="https://github.com/ilyaborz23" target="_blank" rel="noreferrer">
                <svg width="18" height="18" viewBox="0 0 16 16" fill="currentColor" aria-hidden="true">
                  <path d="M8 0C3.58 0 0 3.58 0 8c0 3.54 2.29 6.53 5.47 7.59.4.07.55-.17.55-.38 0-.19-.01-.82-.01-1.49-2.01.37-2.53-.49-2.69-.94-.09-.23-.48-.94-.82-1.13-.28-.15-.68-.52-.01-.53.63-.01 1.08.58 1.23.82.72 1.21 1.87.87 2.33.66.07-.52.28-.87.51-1.07-1.78-.2-3.64-.89-3.64-3.95 0-.87.31-1.59.82-2.15-.08-.2-.36-1.02.08-2.12 0 0 .67-.21 2.2.82.64-.18 1.32-.27 2-.27.68 0 1.36.09 2 .27 1.53-1.04 2.2-.82 2.2-.82.44 1.1.16 1.92.08 2.12.51.56.82 1.27.82 2.15 0 3.07-1.87 3.75-3.65 3.95.29.25.54.73.54 1.48 0 1.07-.01 1.93-.01 2.2 0 .21.15.46.55.38A8.013 8.013 0 0016 8c0-4.42-3.58-8-8-8z" />
                </svg>
                github.com/ilyaborz23
              </a>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
