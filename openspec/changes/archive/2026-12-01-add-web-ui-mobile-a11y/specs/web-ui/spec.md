## MODIFIED Requirements

### Requirement: The shell layout
The web UI's home page (`/`) SHALL show a header with the app title and a sign-out control, a feed pane with a search box above the feed, and a detail pane. With no filament open, the detail pane SHALL show a placeholder asking the user to select a filament. From 768px wide the panes SHALL sit side by side; below 768px the page SHALL be one column with the feed first. The header SHALL start with a "Skip to filaments" link that is visible when focused.

#### Scenario: Signed-in user opens the site
- **WHEN** a signed-in user opens `/`
- **THEN** the page has the header with "Filaments" and a sign-out button, the feed pane with the search box, and the detail pane placeholder

#### Scenario: Phone width
- **WHEN** the page is viewed at phone width with no filament open
- **THEN** it shows one column with the feed pane first and no horizontal scrolling

#### Scenario: Tablet in portrait
- **WHEN** the page is 768px wide
- **THEN** the feed and the detail pane sit side by side

### Requirement: Reading a filament on a phone
Below 768px, an open filament SHALL replace the feed below the header, with a "Back to feed" link that returns to the feed URL without the filament. The feed SHALL stay loaded underneath with its search, filters and scroll position, but SHALL NOT be reachable by keyboard or screen reader and SHALL NOT scroll while the filament is open. Its tags SHALL close the filament and filter the feed by that tag. The page SHALL NOT scroll horizontally, including for long code lines and tables, which SHALL scroll inside their own box.

#### Scenario: Open on a phone
- **WHEN** the web UI user taps a card at phone width
- **THEN** the filament fills the screen below the header with a "Back to feed" link, and the feed underneath is unchanged and inert

#### Scenario: Back to the feed on a phone
- **WHEN** they tap "Back to feed"
- **THEN** the feed shows again at the same search, filters and scroll position

#### Scenario: Tag on a phone
- **WHEN** they tap the `printing` tag in an open filament at phone width
- **THEN** the filament closes, the feed is filtered by `printing`, and the URL is the feed URL with that tag

## ADDED Requirements

### Requirement: Focus follows the open filament
When the detail pane changes without a page load, keyboard focus SHALL move with it: to the filament's title when one opens or Done is pressed, to the title field when Edit is pressed, to the message when the filament isn't found, and back to the closed filament's card (or the search box if that card isn't in the feed) when the filament is closed, deleted or left from a phone tag. The delete confirmation SHALL move focus to its Cancel button when it opens and return it to the Delete button when it closes.

#### Scenario: Open moves focus to the title
- **WHEN** a keyboard user presses Enter on a card
- **THEN** focus is on the filament's title in the detail pane

#### Scenario: Close returns to the card
- **WHEN** they then close the filament
- **THEN** focus is back on that card's link

### Requirement: The page title names the open filament
The document title SHALL be "<title> · Filaments" while a filament is open, "Not found · Filaments" for a filament that doesn't exist, and "Filaments" otherwise, on full page loads and after opening or closing a filament in place.

#### Scenario: Open in place
- **WHEN** the web UI user opens "Shelf brackets"
- **THEN** the browser tab says "Shelf brackets · Filaments"

#### Scenario: Close
- **WHEN** they close it
- **THEN** the tab says "Filaments"

### Requirement: Readable contrast
All text in the web UI and on the login page SHALL meet WCAG AA contrast against its background: at least 4.5:1, or 3:1 for large text. Status text (saved, errors, notices) SHALL also say what it means in words, never by colour alone. Focus indicators SHALL contrast at least 3:1 with the page.

#### Scenario: Saved indicator
- **WHEN** the save indicator says "Saved"
- **THEN** its text contrasts at least 4.5:1 with the pane

#### Scenario: Error on a tinted background
- **WHEN** a "Not saved" message or a sign-in error is shown on its light red background
- **THEN** its text contrasts at least 4.5:1 with that background

### Requirement: Comfortable on a touch screen
Below 768px every button, text field and link control SHALL have a touch target at least 44px tall, tags and filter chips included, without changing how they look; neighbouring tags' touch targets SHALL NOT overlap. Text fields SHALL use at least a 16px font below 768px, so phones don't zoom in when one is focused. Double-tap zoom SHALL NOT delay taps on controls, and the browser's zoom SHALL never be disabled.

#### Scenario: Buttons at phone width
- **WHEN** the page is 375px wide
- **THEN** Edit, Delete, Done, Back to feed, Sign out and the search box are each at least 44px tall

#### Scenario: Tag at phone width
- **WHEN** a short tag such as `art` is shown on a card at 375px wide, next to `music`
- **THEN** a tap up to 11px above or below `art` follows `art`, and a tap on `music` never does
