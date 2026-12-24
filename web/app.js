const h = React.createElement;
const { useState } = React;

async function post(path, body) {
  const options = { method: 'POST', body };
  if (!(body instanceof FormData)) {
    options.headers = { 'Content-Type': 'application/json' };
    options.body = JSON.stringify(body);
  }
  const response = await fetch(path, options);
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'The server could not complete this request.');
  return data;
}

function Career({ match, onChoose, selected, disabled }) {
  const tags = (label, skills) => h('div', { className: 'skills' },
    h('strong', null, label),
    skills.length ? skills.map(skill => h('span', { key: skill }, skill)) : h('span', null, 'None'));
  return h('article', { className: 'card result-card' },
    h('div', { className: 'result-title' },
      h('div', null, h('small', null, match.category), h('h3', null, match.career_name)),
      h('span', { className: 'score' }, match.compatibility + '% match')),
    h('p', null, match.description),
    onChoose && h('button', {
      type: 'button', className: 'choose-career', disabled: selected || disabled,
      onClick: () => onChoose(match.career_name),
    }, selected ? 'Current target' : 'Choose this career'),
    tags('Matched skills', match.matched_skills),
    tags('Skills to build', match.missing_skills),
    h('details', null, h('summary', null, 'Why this match?'),
      h('ul', null, match.reasons.map((reason, index) => h('li', { key: index }, reason)))),
    h('details', null, h('summary', null, 'Learning roadmap'),
      match.roadmap.map(stage => h('section', { key: stage.stage_order },
        h('h4', null, stage.stage_name), h('p', null, [...new Set(stage.topics)].join(' · ')))),
      Object.entries(match.resources).map(([skill, resources]) => h('section', { key: skill },
        h('h4', null, skill),
        h('ul', null, Object.entries(resources).flatMap(([kind, value]) => {
          if (Array.isArray(value)) return value.map(book => h('li', { key: book }, book));
          if (typeof value !== 'string' || !/^https?:\/\//i.test(value)) return [];
          return [h('li', { key: kind }, h('a', { href: value, target: '_blank', rel: 'noopener noreferrer' }, kind.replaceAll('_', ' ')))];
        }))))));
}

function LearningPlan({ plan, busy, onCheck }) {
  const total = plan.stages.reduce((count, stage) => count + new Set(stage.topics).size, 0);
  return h('section', { className: 'card learning-plan', 'aria-labelledby': 'learning-plan-title' },
    h('h2', { id: 'learning-plan-title' }, 'Your learning plan'),
    h('p', null, plan.career),
    h('p', { role: 'status' }, plan.completed.length + ' of ' + total + ' topics completed'),
    h('progress', { max: total, value: plan.completed.length, 'aria-label': 'Roadmap progress' }),
    h('fieldset', { disabled: busy },
      plan.stages.map(stage => h('section', { key: stage.stage_order },
        h('h3', null, stage.stage_name),
        [...new Set(stage.topics)].map(topic => h('label', { key: topic },
          h('input', {
            type: 'checkbox',
            checked: plan.completed.some(([order, name]) => order === stage.stage_order && name === topic),
            onChange: event => onCheck([stage.stage_order, topic], event.target.checked),
          }), topic))))));
}

function Explorer({ user }) {
  const [profile, setProfile] = useState({ skills: '', interests: '', education: '', experience: 0, career_goal: '' });
  const [results, setResults] = useState(null);
  const [plan, setPlan] = useState(null);
  const [planBusy, setPlanBusy] = useState(false);
  const [planError, setPlanError] = useState('');
  const resultsHeading = React.useRef(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState('Loading your saved profile…');

  React.useEffect(() => {
    let active = true;
    async function restore() {
      try {
        const response = await fetch('/api/assessment');
        if (!response.ok) throw new Error('Could not load your saved profile.');
        const { assessment } = await response.json();
        if (active && assessment) {
          setProfile(assessment.profile);
          setResults(assessment.results);
          setNotice('Your saved profile and career matches were restored.');
        }
      } catch (failure) {
        if (active) setError(failure.message);
      } finally {
        if (active) setBusy('');
      }
    }
    restore();
    return () => { active = false; };
  }, []);

  React.useEffect(() => {
    if (!user) return;
    let active = true;
    setPlanBusy(true);
    fetch('/api/learning-plan').then(response => {
      if (!response.ok) throw new Error('Could not load your learning plan.');
      return response.json();
    }).then(data => { if (active) setPlan(data.plan); })
      .catch(failure => { if (active) setPlanError(failure.message); })
      .finally(() => { if (active) setPlanBusy(false); });
    return () => { active = false; };
  }, [user]);

  async function updatePlan(change) {
    setPlanBusy(true);
    setPlanError('');
    try {
      const data = await post('/api/learning-plan', change);
      setPlan(data.plan);
    } catch (failure) {
      setPlanError(failure.message);
    } finally {
      setPlanBusy(false);
    }
  }

  function chooseCareer(career) {
    if (plan && plan.completed.length &&
        !window.confirm('Switch careers and start a new roadmap checklist?')) return;
    updatePlan({ action: 'choose', career });
  }

  function update(event) {
    setNotice('');
    const { name, value } = event.target;
    setProfile(previous => ({ ...previous, [name]: value }));
  }
  async function run(action, task) {
    setBusy(action);
    setError('');
    try { await task(); }
    catch (failure) { setError(failure.message); }
    finally { setBusy(''); }
  }
  function upload(event) {
    const file = event.target.files[0];
    if (!file) return;
    event.target.value = '';
    run('Parsing your résumé…', async () => {
      setNotice('');
      const form = new FormData();
      form.append('resume', file);
      const { profile: parsed } = await post('/api/resume', form);
      setProfile(previous => ({
        ...previous, skills: parsed.skills.join(', '), interests: parsed.interests.join(', '),
        education: parsed.education, experience: parsed.experience,
      }));
      setNotice('Résumé imported. Review the extracted details before continuing.');
    });
  }
  function submit(event) {
    event.preventDefault();
    run('Finding your matches…', async () => {
      const data = await post('/api/recommendations', { ...profile, experience: Number(profile.experience) });
      setResults(data.results);
      setNotice(data.saved ? 'Profile and career matches saved to your account.' : '');
      const heading = resultsHeading.current;
      if (heading) {
        heading.focus({ preventScroll: true });
        heading.scrollIntoView({
          block: 'start',
          behavior: window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth',
        });
      }
    });
  }
  function field(name, label, options = {}) {
    return h('label', { key: name }, label,
      h('input', { name, value: profile[name], onChange: update, ...options }));
  }
  return h(React.Fragment, null,

    h('main', null,
      h('div', { className: 'intro' }, h('h1', null, 'Find your next career path.'),
        h('p', null, 'See which roles fit your skills and what to learn next.')),
      h('div', { className: 'layout' },
        h('form', { className: 'card profile', onSubmit: submit },
          h('h2', null, 'Your profile'),
          h('small', null, 'Finding matches while signed in saves your profile and latest results.'),
          h('label', { className: 'upload' }, 'Import a résumé', h('input', {
            type: 'file', accept: '.pdf,.txt', onChange: upload, disabled: !!busy,
          }), h('small', null, 'PDF or TXT, up to 5 MB')),
          h('p', { role: 'status' }, busy || notice),
          h('fieldset', { disabled: !!busy },
            field('skills', 'Skills', { required: true, placeholder: 'Python, SQL, Git' }),
            field('interests', 'Interests', { placeholder: 'Coding, automation' }),
            h('small', null, 'Separate skills and interests with commas.'),
            field('education', 'Education', { placeholder: 'Bachelor, Master, or Diploma' }),
            field('experience', 'Years of experience', { type: 'number', min: 0, max: 80, step: 'any' }),
            field('career_goal', 'Career goal (optional)', { placeholder: 'Python Developer' }),
            h('button', { type: 'submit' }, 'Find career matches')),
          error && h('p', { role: 'alert', className: 'error' }, error)),
        h('section', { 'aria-label': 'Career matches' },
          h('h2', { ref: resultsHeading, tabIndex: -1, className: 'results-heading' }, 'Career matches'),
          planError && h('p', { role: 'alert', className: 'error' }, planError),
          user && plan && h(LearningPlan, {
            plan, busy: planBusy,
            onCheck: (topic, done) => updatePlan({ action: 'check', career: plan.career, topic, done }),
          }),
          results === null
            ? h('div', { className: 'card empty' }, 'Add your skills or import a résumé to see your ranked matches here.')
            : results.length
              ? results.map(match => h(Career, {
                  key: match.career_name, match, onChoose: user ? chooseCareer : null,
                  selected: plan?.career === match.career_name, disabled: planBusy || !!busy,
                }))
              : h('p', null, 'No careers were found.')))));
}

function AccountForm({ signup, onSuccess }) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault();
    const fields = Object.fromEntries(new FormData(event.currentTarget));
    setError('');
    setBusy(true);
    try {
      const { user } = await post(signup ? '/api/signup' : '/api/login', fields);
      onSuccess(user);
    } catch (failure) {
      setError(failure.message);
    } finally {
      setBusy(false);
    }
  }
  const heading = signup ? 'Create your account' : 'Welcome back';
  return h('main', { className: 'account' },
    h('form', { className: 'card', onSubmit: submit },
      h('h1', null, heading),
      h('fieldset', { disabled: busy },
        signup && h('label', null, 'Name', h('input', { name: 'name', required: true, maxLength: 80, autoComplete: 'name' })),
        h('label', null, 'Email', h('input', { name: 'email', type: 'email', required: true, maxLength: 254, autoComplete: 'email' })),
        h('label', null, 'Password', h('input', {
          name: 'password', type: 'password', required: true, maxLength: 128,
          minLength: signup ? 12 : undefined, autoComplete: signup ? 'new-password' : 'current-password',
        })),
        signup && h('small', null, 'Use at least 12 characters.'),
        h('button', { type: 'submit' }, busy ? 'Please wait…' : signup ? 'Sign up' : 'Log in')),
      error && h('p', { role: 'alert', className: 'error' }, error),
      h('p', null, signup ? 'Already have an account? ' : 'New to Career Compass? ',
        h('a', { href: signup ? '/login' : '/signup' }, signup ? 'Log in' : 'Sign up'))));
}

function Home({ user }) {
  return h('main', null,
    h('section', { className: 'hero' },
      h('h1', null, 'Find a career that fits your skills.'),
      h('p', null, 'Import your résumé or enter your skills to explore career matches, understand skill gaps, and build a learning plan.'),
      h('div', { className: 'actions' },
        h('a', { className: 'primary-link', href: '/explore' }, 'Explore careers'),
        !user && h('a', { href: '/signup' }, 'Create an account'))),
    h('section', { className: 'overview', 'aria-label': 'How Career Compass works' },
      ...[
        ['Build your profile', 'Add your skills manually or import a PDF or text résumé.'],
        ['Compare career matches', 'See your strongest matches and the skills each role requires.'],
        ['Plan what to learn', 'Open a career roadmap and find resources for the skills you want to build.'],
      ].map(([title, description]) => h('article', { className: 'card', key: title }, h('h2', null, title), h('p', null, description)))));
}

function App() {
  const [user, setUser] = useState(null);
  const [sessionError, setSessionError] = useState('');
  const [signingOut, setSigningOut] = useState(false);
  React.useEffect(() => {
    fetch('/api/session').then(response => {
      if (!response.ok) throw new Error('Could not check your sign-in status.');
      return response.json();
    }).then(data => setUser(data.user)).catch(error => setSessionError(error.message));
  }, []);

  async function logout() {
    setSigningOut(true);
    setSessionError('');
    try {
      await post('/api/logout', {});
      setUser(null);
      window.location.assign('/');
    } catch (error) {
      setSessionError(error.message);
    } finally {
      setSigningOut(false);
    }
  }

  const path = window.location.pathname;
  return h(React.Fragment, null,
    h('header', { className: 'site-header' },
      h('a', { className: 'brand', href: '/' }, h('span', { 'aria-hidden': true }, '✦'), 'Career Compass'),
      h('nav', { 'aria-label': 'Main navigation' },
        h('a', { href: '/', 'aria-current': path === '/' ? 'page' : undefined }, 'Home'),
        h('a', { href: '/explore', 'aria-current': path === '/explore' ? 'page' : undefined }, 'Explore'),
        user
          ? h(React.Fragment, null, h('span', null, user.name), h('button', { type: 'button', className: 'nav-button', onClick: logout, disabled: signingOut }, 'Log out'))
          : h(React.Fragment, null, h('a', { href: '/login' }, 'Log in'), h('a', { href: '/signup' }, 'Sign up')))),
    sessionError && h('p', { role: 'alert', className: 'session-error' }, sessionError),
    path === '/explore' ? h(Explorer, { user })
      : path === '/login' || path === '/signup'
        ? h(AccountForm, { signup: path === '/signup', onSuccess: () => window.location.assign('/explore') })
        : h(Home, { user }));
}

ReactDOM.createRoot(document.getElementById('root')).render(h(App));
