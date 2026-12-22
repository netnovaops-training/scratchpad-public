// Clicking the icon opens the panel for this tab. The click is also what lets the panel read this one page.
chrome.action.onClicked.addListener(t => chrome.sidePanel.open({windowId: t.windowId}));
