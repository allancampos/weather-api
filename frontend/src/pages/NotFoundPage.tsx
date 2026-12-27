import { Link } from "react-router";

import { PageTitle } from "../components/layout/PageTitle";
import { buttonStyle } from "../components/ui/buttonStyle";

export function NotFoundPage() {
  return (
    <div className="grid justify-items-start">
      <PageTitle>There’s no page here</PageTitle>
      <p className="mb-6 max-w-prose">
        The address may be mistyped, or the page may have moved. Search for a city, or start again.
      </p>
      <Link to="/" className={buttonStyle("primary")}>
        Go to the start page
      </Link>
    </div>
  );
}
