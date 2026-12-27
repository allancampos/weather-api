/** The heading of a page, and the title of its browser tab. */
export function PageTitle({ children }: { children: string }) {
  return (
    <>
      <title>{`${children} | Atmos`}</title>
      <h1 className="mb-6 text-3xl">{children}</h1>
    </>
  );
}
