import Logo from "../Logo/Logo";
import "./About.css";

const steps = [
  { title: "You write", text: "Type a message on the home page and press Enter." },
  { title: "The server asks Gemini", text: "The FastAPI server sends your message together with the whole conversation to Gemini, so Nova keeps the context." },
  { title: "Saved and shown", text: "The question and the answer are saved in MySQL and appear in the chat." },
];

const stack = [
  { icon: "⚛️", name: "React", text: "Vite, React Router, Axios" },
  { icon: "🐍", name: "FastAPI", text: "Python REST API" },
  { icon: "🤖", name: "Gemini", text: "Google Gemini API, server side only" },
  { icon: "🗄️", name: "MySQL", text: "Every conversation and message" },
];

export default function About() {
  return (
    <div className="About">
      <div className="container">
        <header className="hero">
          <Logo size={96} animated className="sparkle" />
          <h1>Nova</h1>
          <p>
            Your AI chat assistant, powered by Google Gemini.
            Ask, follow up, and start a new chat whenever you like.
          </p>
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
              <p className="role">Full Stack Web Developer student · John Bryce</p>
              <p>
                Final project of the Full Stack Web Developer course:
                Database · Python · REST API · React · GenAI.
              </p>
            </div>
          </div>
        </section>
      </div>
    </div>
  );
}
