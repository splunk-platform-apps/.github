import clsx from 'clsx';
import Heading from '@theme/Heading';
import styles from './styles.module.css';
import useDocusaurusContext from '@docusaurus/useDocusaurusContext';
import { useAllDocsData, type GlobalVersion } from '@docusaurus/plugin-content-docs/client';
import Link from '@docusaurus/Link';

type ReadmeModule = {
  metadata?: { permalink: string };
  toc?: { id: string; value: string }[];
};

declare const require: NodeRequire & {
  context(directory: string, recursive: boolean, match: RegExp): {
    (key: string): ReadmeModule;
    keys(): string[];
  };
};

// Some sites have no README. Load the top-level README when present so we can
// use the heading IDs Docusaurus already computed for it.
const readmeModules = require.context('@site/docs', false, /^\.\/readme\.mdx?$/i);

const FeatureList = [
  {
    title: 'Getting Started',
    keywords: ['getting started'],
    Svg: require('@site/static/img/rocket.svg').default,
    description: (
      <>Everything you need to  get up and running.</>
    ),
  },
  {
    title: 'Releases',
    Svg: require('@site/static/img/megaphone.svg').default,
    description: (
      <>View the version history and detailed changelog.</>
    ),
  },
  {
    title: 'Usage',
    keywords: ['usage', 'configuration'],
    Svg: require('@site/static/img/lightbulb.svg').default,
    description: (
      <>Learn how to set up and maximize this app.</>
    ),
  },
  {
    title: 'Compatibility',
    keywords: ['versions supported'],
    Svg: require('@site/static/img/checkmark.svg').default,
    description: (
      <>Supported Splunk products, versions, platform requirements.</>
    ),
  },
];

function normalize(value: string) {
  return value.toLowerCase().replace(/[-_\s]/g, '');
}

function getCardLink(keywords: string[], version?: GlobalVersion) {
  if (!version) {
    return '/docs';
  }

  const { docs, mainDocId } = version;
  const targets = keywords.map(normalize);

  // Match the compiled README to a route in this version before using its headings.
  const readme = readmeModules.keys().map(readmeModules).find(({ metadata }) =>
    docs.some(({ path }) => path === metadata?.permalink),
  );
  const readmePath = readme?.metadata?.permalink ??
    docs.find(({ id }) => id.toLowerCase() === 'readme')?.path;

  // For a dedicated page, match its file or folder name or its custom URL slug.
  // Check each keyword in order, with whole names before partial matches.
  const pages = docs.filter(({ path }) => path !== readmePath).map(({ id, path }) => {
    const slug = path.split('/').filter(Boolean).pop() ?? '';
    return { path, names: [...id.split('/'), slug].map(normalize) };
  });
  for (const target of targets) {
    const page = pages.find(({ names }) => names.includes(target)) ??
      pages.find(({ names }) => names.some((name) => name.includes(target)));
    if (page) {
      return page.path;
    }
  }

  // In a single-page README, link to a real heading, including custom IDs.
  for (const target of targets) {
    const heading = readme?.toc?.find(({ id, value }) =>
      normalize(id) === target || normalize(value) === target,
    );
    if (readmePath && heading) {
      return `${readmePath}#${encodeURIComponent(heading.id)}`;
    }
  }

  // With no matching page or section, use the README or docs landing page.
  const landingPage = docs.find(({ id }) => id === mainDocId);
  return readmePath ?? landingPage?.path ?? docs[0]?.path ?? '/docs';
}

function Feature({ title, Svg, description, to }) {
  return (
    <div className={clsx('col col--6', styles.featureItem)}>
      <Link to={to} className={styles.card}>
        <div className="text--center">
          <Svg className={styles.featureSvg} role="img" />
        </div>
        <div className="text--center padding-horiz--md">
          <Heading as="h3">{title}</Heading>
          <p>{description}</p>
        </div>
      </Link >
    </div>
  );
}

export default function HomepageFeatures(): JSX.Element {
  const docsData = useAllDocsData();
  const plugin = docsData.default ?? Object.values(docsData)[0];
  const version = plugin?.versions.find(({ isLast }) => isLast) ?? plugin?.versions[0];
  const { siteConfig } = useDocusaurusContext();
  const { organizationName, projectName } = siteConfig;
  const releasesUrl = `https://github.com/${organizationName}/${projectName}/releases`;

  return (
    <section className={styles.features}>
      <svg width="0" height="0" style={{ position: 'absolute' }} aria-hidden="true">
        <defs>
          <linearGradient id="featureGrad" x1="0" y1="0" x2="1" y2="1">
            <stop offset="5%" style={{ stopColor: 'var(--feature-splk-color-1)' }} />
            <stop offset="40%" style={{ stopColor: 'var(--feature-splk-color-2)' }} />
            <stop offset="85%" style={{ stopColor: 'var(--feature-splk-color-3)' }} />
          </linearGradient>
        </defs>
      </svg>

      <div className="container">
        <div className="row">
          {/* Releases has no docs keywords and links to the repository. */}
          {FeatureList.map(({ keywords, ...feature }) => (
            <Feature
              key={feature.title}
              {...feature}
              to={keywords ? getCardLink(keywords, version) : releasesUrl}
            />
          ))}
        </div>
      </div>
    </section>
  );
}
