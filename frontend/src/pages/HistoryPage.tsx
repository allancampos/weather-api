import { PageTitle } from "../components/layout/PageTitle";
import { SearchList } from "../components/places/SearchList";
import { Button } from "../components/ui/Button";
import { EmptyNotice, ErrorNotice, Loading } from "../components/ui/Notices";
import { useHistory } from "../hooks/useAccount";

export function HistoryPage() {
  const history = useHistory();
  return (
    <>
      <PageTitle>Search history</PageTitle>
      {history.data === undefined ? (
        history.isError ? (
          <ErrorNotice error={history.error} onRetry={history.refetch} />
        ) : (
          <Loading label="Loading your searches" className="h-60" />
        )
      ) : history.data.length === 0 ? (
        <EmptyNotice title="No searches yet">
          Cities you search for are listed here, with the temperature at that moment.
        </EmptyNotice>
      ) : (
        <div className="grid justify-items-start gap-6">
          <div className="w-full">
            <SearchList entries={history.data} />
          </div>
          {history.isFetchNextPageError && <ErrorNotice error={history.error} />}
          {history.hasNextPage && (
            <Button
              variant="secondary"
              isBusy={history.isFetchingNextPage}
              onClick={() => void history.fetchNextPage()}
            >
              Show older searches
            </Button>
          )}
        </div>
      )}
    </>
  );
}
