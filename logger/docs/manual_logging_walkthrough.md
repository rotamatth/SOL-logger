# Manual Logging Walkthrough

This file documents the current SOL logging event types and gives a short
manual walkthrough for checking that each event family is still emitted in the
expected user flow.

Events are kept in the browser and uploaded when a page loads, every minute, when
the page is hidden or closed, and when a task is submitted. During a manual check,
the saved log therefore grows while the task is still open.

## Event catalogue

### Session and task flow

- `idSubmitted`: emitted when the run of an ID is started: after the practice question, or on the ID page when there is no practice. Setting the ID before the practice emits nothing.
- `TaskStarted`: emitted once when the first-answer screen is first shown for an attempt/question.
- `OwnKnowledgeAnswerSubmitted`: emitted once with the confirmed original first answer, outcome, confidence and `answerPhase: pre-search`.
- `OwnKnowledgeAnswerChanged`: emitted at most once per question, by the server, when a confirmed "Non lo so" is replaced with a written answer before the question's first search. It carries the new `answer`, `confidence`, `outcome: answered`, `previousOutcome: unknown` and `answerPhase: pre-search`; the original `OwnKnowledgeAnswerSubmitted` stays in the log.
- `ClickedOnSendAndTerminateTask`: emitted when the answer box is opened from the task button.
- `OpenedAnswerBox`: emitted whenever the answer modal is shown.
- `AnswerBoxClosed`: emitted when the answer modal is closed with the x button or by continuing search.
- `EndTaskDialogClosed`: emitted when the end-task confirmation dialog is closed with the x button.
- `EndTaskConfirmationClosed`: emitted with the x-button close path for the end-task confirmation dialog.
- `TaskContinued`: emitted when the user backs out of ending the task.
- `ClickedEndTaskConfirmation`: emitted when the user confirms final task submission.
- `TaskEnded`: emitted when the task is submitted with an answer.

### Search input and autocomplete

- `autocompleteSuggestionsShown`: emitted when autocomplete suggestions are displayed.

- `queryBoxFocused`: emitted when the search input receives focus.
- `queryCleared`: emitted when the user empties the search input with the clear
  button next to it.
- `hoverOverQuerySuggestions`: emitted when the user hovers over an autocomplete suggestion.
- `choseAutoCompleteSuggestion`: emitted when the user selects an autocomplete suggestion.
- `querySubmitted`: emitted when a search query is submitted.

### SERP and result interaction

- `searchResultGenerated`: emitted once for each result rendered on a normal SERP.
- `searchNoResults`: emitted when the no-results state is rendered.
- `generatedDidYouMean`: emitted when a corrected-query suggestion appears.
- `hoverOverDidYouMean`: emitted when the user hovers over the corrected-query suggestion.
- `clickedDidYouMeanSuggestion`: emitted when the user clicks the corrected-query suggestion.
- `cursorEnteredSnippet`: emitted when the mouse enters a result card or snippet. Mouse only: a finger on a tablet emits nothing.
- `cursorLeftSnippet`: emitted when the mouse leaves a result card or snippet. Mouse only.
- `resultExposureStarted`: emitted when a result is at least 50 percent visible for at least 250 ms.
- `resultExposureEnded`: emitted when an active result exposure ends.
- `clickedResult`: emitted when the user clicks a search result link. Tapping the same link again while its page loads is one event; tapping another result is a new one.
- `pageNavigationClicked`: emitted when the user clicks SERP pagination. A greyed-out link emits nothing.
- `customBackButtonClicked`: emitted when the app-level back button is clicked, including the current URL and destination URL.
- `logoOnSerpClicked`: emitted when the SERP logo link is clicked.
- `taskQuestionHelpClicked`: emitted when the task help modal is opened.
- `taskQuestionHelpClosed`: emitted when the task help modal is closed.
- `firstAnswerOpened`: emitted when the persisted first answer is opened in search, results, or the resource viewer.
- `firstAnswerClosed`: emitted on button, Escape, backdrop, or pagehide closure; includes the reason without copying the answer text.

A tap repeated on the same link within 4 seconds, while the next page loads, is logged and followed once. This
covers results, pagination, the app's back buttons, the logo and the corrected-query suggestion.

### Resource viewer and iframe tracking

- `webpageOpened`: emitted when the embedded resource viewer opens.
- `resourceViewStarted`: emitted when the resource dwell session starts.
- `webpageLoadSucceeded`: emitted when the iframe check says the resource should load.
- `webpageLoadFailed`: emitted when the iframe check says the resource is blocked.
- `webpageLoadCheckUnknown`: emitted when iframe load status cannot be determined; `reason`
  says why (for example `not-a-search-result` for an address that was not a result in this task).
- `iframeNavigation`: emitted when a readable iframe navigates to a different URL.
- `iframeBackNavigation`: emitted when the viewer back button navigates inside readable iframe history.
- `iframeNavigationTrackingLimited`: emitted when iframe navigation cannot be inspected because of cross-origin restrictions.
- `webpageClosed`: emitted when the resource view closes through back, page unload, or task end.
- `resourceViewEnded`: emitted when the resource dwell session ends.

### Browser back blocking

- `browserBackBlocked`: emitted when native browser back navigation is intercepted, blocked, or redirected back to the latest allowed app URL, including the current URL and target URL. `reason` is `popstate` when the page simply stayed, `pageshow` or `back-forward-load` when the browser reached an earlier page and was sent on. Every child page blocks back (`static/back-guard.js`), but only pages with the logger record it: the question introductions and the review pages block without an event.

### Completion

- `sessionCompleted`: emitted once when the final completion handoff is opened.
- `RecapAnswerEdited`: emitted for each committed final-answer revision, with before/after text and target session, attempt and task.
- `studySessionFinished`: emitted once after saving the session with its PDF.
- `experimentFinished`: emitted when saving the final session of the study.

### Errors

- `searchError`: emitted when the search error page is rendered for a search-engine error.

### Tablet and connection (connection-watch.js)

- `pageHidden`: the app stayed hidden for more than 1.5 seconds (another app, the home screen, a locked screen). Moving to the next page does not count. Carries `page`.
- `pageVisible`: the app is visible again after `pageHidden`. Carries `page` and `hiddenSeconds`.
- `connectionLost`: the tablet's signal to the server failed twice in a row (`reason: no-answer`) or the tablet went offline (`reason: offline`); the page shows "Il collegamento non funziona. Alza la mano e chiama un adulto." Carries `page` and `reason`.
- `connectionBack`: the server answered again and the notice closed. Carries `page` and `lostSeconds`.

## Event inventory

<!-- event-inventory:start -->
- `connectionBack`
- `connectionLost`
- `pageHidden`
- `pageVisible`
- `OwnKnowledgeAnswerSubmitted`
- `OwnKnowledgeAnswerChanged`
- `autocompleteSuggestionsShown`
- `AnswerBoxClosed`
- `ClickedEndTaskConfirmation`
- `ClickedOnSendAndTerminateTask`
- `EndTaskConfirmationClosed`
- `EndTaskDialogClosed`
- `OpenedAnswerBox`
- `TaskContinued`
- `TaskEnded`
- `TaskStarted`
- `browserBackBlocked`
- `choseAutoCompleteSuggestion`
- `clickedDidYouMeanSuggestion`
- `clickedResult`
- `cursorEnteredSnippet`
- `cursorLeftSnippet`
- `customBackButtonClicked`
- `experimentFinished`
- `firstAnswerClosed`
- `firstAnswerOpened`
- `generatedDidYouMean`
- `hoverOverDidYouMean`
- `hoverOverQuerySuggestions`
- `idSubmitted`
- `iframeBackNavigation`
- `iframeNavigation`
- `iframeNavigationTrackingLimited`
- `logoOnSerpClicked`
- `pageNavigationClicked`
- `queryBoxFocused`
- `queryCleared`
- `querySubmitted`
- `resourceViewEnded`
- `resourceViewStarted`
- `resultExposureEnded`
- `resultExposureStarted`
- `searchError`
- `searchNoResults`
- `searchResultGenerated`
- `sessionCompleted`
- `RecapAnswerEdited`
- `studySessionFinished`
- `taskQuestionHelpClicked`
- `taskQuestionHelpClosed`
- `webpageClosed`
- `webpageLoadCheckUnknown`
- `webpageLoadFailed`
- `webpageLoadSucceeded`
- `webpageOpened`
<!-- event-inventory:end -->

## Setup

Start the app with a clean browser profile or clear local storage before the
run. Use a test participant ID that exists in `data/uids.txt`, then keep the
generated full log and per-task log open while exercising the flow.

### 1. Start a session

Submit a valid participant ID and open the first task. Type an answer, select
an initial confidence and confirm it (also test confirmed “Non lo so”). Confirm that
`idSubmitted` appears before `TaskStarted` and that following events carry the
same `sessionID` and `uid`.

### 2. Exercise search input logging

Focus the search box, type at least three characters, hover an autocomplete
option if one appears, select a suggestion, and submit a query. Confirm
`queryBoxFocused`, `hoverOverQuerySuggestions`, `choseAutoCompleteSuggestion`,
and `querySubmitted` where applicable. Type a word, wait for the suggestions and add a space: there is no second
`autocompleteSuggestionsShown`. Tap "Cerca" with an empty box: a message appears and there is no `querySubmitted`.

### 3. Exercise normal SERP logging

Run a query that returns results. Confirm one `searchResultGenerated` per
visible result, then move the mouse over a result card to check
`cursorEnteredSnippet` and `cursorLeftSnippet`. Scroll so a result remains
visible long enough to trigger `resultExposureStarted`, then move away from it
to trigger `resultExposureEnded`.

### 4. Exercise pagination and SERP return logging

Click a pagination control and confirm `pageNavigationClicked`. Use the
app-level back button from a resource page and confirm
`customBackButtonClicked.fromURL` is the resource view and
`customBackButtonClicked.toURL` is the destination SERP. Click the SERP back
button and confirm `customBackButtonClicked.toURL` points to the search page.
Press the browser Back button and confirm the current app page stays in place
while `browserBackBlocked` is logged with `fromURL` and `toURL`.

### 5. Exercise did-you-mean and no-result logging

Run a query that produces a corrected-query suggestion. Confirm
`generatedDidYouMean`, then hover and click the suggestion to confirm
`hoverOverDidYouMean` and `clickedDidYouMeanSuggestion`. Run a query with no
results and confirm `searchNoResults`.

### 6. Exercise resource page logging

Click a result title and confirm `clickedResult`, `webpageOpened`, and
`resourceViewStarted`. Confirm exactly one of `webpageLoadSucceeded`,
`webpageLoadFailed`, or `webpageLoadCheckUnknown`. Leave the resource view with
the app-level back button or by ending the task, then confirm `webpageClosed`
and `resourceViewEnded`. Pressing the native browser Back button from the
resource view should keep the resource page open and log `browserBackBlocked`,
including `fromURL` and `toURL`.

### 7. Exercise iframe navigation logging

On a resource that allows readable iframe navigation, click an internal link and
confirm `iframeNavigation`. Use the viewer back button while iframe history is
available and confirm `iframeBackNavigation`. On cross-origin pages, confirm
`iframeNavigationTrackingLimited` may appear instead of detailed iframe
navigation.

### 8. Exercise answer modal and task-end logging

Open **La mia prima risposta** after confirming an answer (also try confirmed
**Non lo so**). Confirm read-only content and paired `firstAnswerOpened` /
`firstAnswerClosed` events in FULL/per-task logs, including after a page restore.

Open the answer modal and confirm `ClickedOnSendAndTerminateTask` and
`OpenedAnswerBox`. Close it once to confirm `AnswerBoxClosed`, then reopen it,
enter an answer, and continue through the confirmation dialog. Confirm
`ClickedEndTaskConfirmation` and `TaskEnded`. If the confirmation dialog is
closed instead, confirm `EndTaskDialogClosed`, `EndTaskConfirmationClosed`, and
`TaskContinued`.

### 9. Exercise completion logging

Confirm all three final answers and continue through the question reviews.
Opening the recap writes `sessionCompleted` once. Edit a final answer and move
to another question before saving. The hidden answer should still generate one
`RecapAnswerEdited` with its original target and the current editing session.
Save the session and download the PDF. Expect one `studySessionFinished`, and
`experimentFinished` only for session 3. Simulate a failed save and retry before
using «Ricomincia l’attività». Confirm that the retry publishes each event once,
then check that the participant returns to welcome.

### 10. Exercise search error logging

Force or simulate a search-engine error path and confirm `searchError` is
written with the attempted query and error label.

## Final checks

Search one question, then another, then the first one again. Confirm that each of the three searches has its own
`searchResultGenerated` events. Reload the page and confirm that no more are added.

Tap a result twice quickly, then go back. Confirm one `clickedResult` and no second set of `searchResultGenerated`.
The log checker (`tools/check_logs.py`) lists such repeats in logs collected before 25 December 2026, without
changing them.

Run the offline log checker against the generated full log and per-task logs.
Confirm required fields are present, result exposure start/end events are
paired, resource view start/end events are paired, and no duplicate consecutive
`querySubmitted` event appears for the same task and query.
