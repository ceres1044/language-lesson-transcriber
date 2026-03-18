# Notion Database Setup

## Create the Database

1. Open Notion
2. Create a new full-page database (Table view recommended)
3. Set up these properties:

| Property Name | Type | Purpose |
|---|---|---|
| Target (or Korean, etc.) | Title | The word/phrase in target language |
| English | Text | English translation |
| Type | Select | Vocabulary, Phrase, Grammar Point, Teacher Correction |
| Example | Text | Example sentences with translations |
| Confidence | Select | High, Medium, Low |
| Session Date | Date | When this was learned |
| Status | Select | To Review, Learning, Mastered |
| Notes | Text | Context, correction details |

### Select Options

**Type:**
- Vocabulary
- Phrase
- Grammar Point
- Teacher Correction

**Confidence:**
- High
- Medium
- Low

**Status:**
- To Review (default for new items)
- Learning
- Mastered

## Connect the Integration

1. Go to https://www.notion.com/profile/integrations
2. Create a new integration (or use existing)
3. Copy the integration token (starts with `ntn_`)
4. In your database page, click Share > Invite
5. Select your integration
6. The integration now has read/write access

## Get the Database ID

From the database URL:
```
https://www.notion.so/yourworkspace/2fec304724b580a09dc7dda515f728ea?v=...
                                    ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
                                    This is your database ID
```

Copy just the ID part (32 hex characters, no hyphens needed).

## Recommended Views

Create these views for efficient studying:

### 1. "To Review" (Filtered)
- Filter: Status = "To Review"
- Sort: Session Date (newest first)
- Use after each lesson to review new items

### 2. "By Type" (Grouped)
- Group by: Type
- Sort: Session Date
- See all vocabulary, phrases, grammar separately

### 3. "By Session" (Grouped)
- Group by: Session Date
- Sort: Type
- Review what you learned in each lesson

### 4. "Corrections Only" (Filtered)
- Filter: Type = "Teacher Correction"
- Sort: Session Date (newest first)
- Focus on mistakes to avoid repeating them

### 5. "High Confidence" (Filtered)
- Filter: Confidence = "High"
- These are items explicitly taught — prioritize learning them
