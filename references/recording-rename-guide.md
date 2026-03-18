# Recording Rename Guide

## Why Rename?

The skill extracts lesson dates from filenames to label when each piece of knowledge was learned. Platform-default names (like Zoom's `GMT20260317-140000_Recording.mp4`) are hard to read and may not work with all date parsers.

Recommended format: `{Language}_Class_MM_DD_YYYY.{ext}`
Example: `Korean_Class_03_17_2026.mp4`

## Option 1: Rename Script (Built-In)

```bash
# Interactive mode (prompts for confirmation)
python scripts/rename_recordings.py

# Auto-detect dates and rename without prompting
python scripts/rename_recordings.py --auto

# Preview without renaming
python scripts/rename_recordings.py --dry-run

# Specify source directory
python scripts/rename_recordings.py --source ~/Downloads/recordings
```

The script auto-detects dates from:
- Google Meet: `Korean class-20260317T140000Z.mp4`
- Zoom: `GMT20260317-140000_Recording.mp4`
- ISO date: `2026-03-17_lesson.mp3`
- US date: `03-17-2026_class.mp4`

## Option 2: Google Apps Script (For Google Meet Users)

If you record lessons via Google Meet and they save to Google Drive, you can automate renaming with Google Apps Script.

### Setup

1. Go to https://script.google.com
2. Create a new project
3. Paste this script:

```javascript
/**
 * Rename Google Meet recordings to a consistent format.
 * Moves them to a dedicated lessons folder.
 *
 * Trigger: Set up a time-based trigger to run every hour or daily.
 */

function renameAndMoveMeetRecordings() {
  // CONFIGURE THESE:
  var LANGUAGE = "Korean";
  var SOURCE_FOLDER_NAME = "Meet Recordings";
  var DEST_FOLDER_NAME = "Korean Lessons";  // Create this folder first!

  var sourceFolders = DriveApp.getFoldersByName(SOURCE_FOLDER_NAME);
  if (!sourceFolders.hasNext()) {
    Logger.log("Source folder not found: " + SOURCE_FOLDER_NAME);
    return;
  }
  var source = sourceFolders.next();

  var destFolders = DriveApp.getFoldersByName(DEST_FOLDER_NAME);
  if (!destFolders.hasNext()) {
    Logger.log("Destination folder not found: " + DEST_FOLDER_NAME);
    return;
  }
  var dest = destFolders.next();

  var files = source.getFiles();
  while (files.hasNext()) {
    var file = files.next();
    var name = file.getName();

    // Skip non-video files
    if (!name.match(/\.(mp4|mov|m4v|webm)$/i)) continue;

    // Skip already renamed files
    if (name.match(new RegExp(LANGUAGE + "_Class_\\d{2}_\\d{2}_\\d{4}"))) continue;

    // Try to extract date from filename or file creation date
    var date = extractDate(name) || file.getDateCreated();

    var month = ("0" + (date.getMonth() + 1)).slice(-2);
    var day = ("0" + date.getDate()).slice(-2);
    var year = date.getFullYear();

    var ext = name.split(".").pop();
    var newName = LANGUAGE + "_Class_" + month + "_" + day + "_" + year + "." + ext;

    // Rename and move
    file.setName(newName);
    dest.addFile(file);
    source.removeFile(file);

    Logger.log("Renamed: " + name + " -> " + newName);
  }
}

function extractDate(filename) {
  // Try Google Meet format: "Korean class-20260317T140000Z"
  var match = filename.match(/(\d{4})(\d{2})(\d{2})T\d{6}/);
  if (match) {
    return new Date(match[1], parseInt(match[2]) - 1, match[3]);
  }

  // Try other common formats
  match = filename.match(/(\d{4})-(\d{2})-(\d{2})/);
  if (match) {
    return new Date(match[1], parseInt(match[2]) - 1, match[3]);
  }

  return null;
}
```

4. Set up a trigger:
   - Click the clock icon (Triggers)
   - Add Trigger > `renameAndMoveMeetRecordings`
   - Time-driven > Hour timer > Every hour (or as needed)

### What It Does
1. Scans your "Meet Recordings" folder
2. Extracts the date from the filename or file creation date
3. Renames to `Korean_Class_MM_DD_YYYY.mp4`
4. Moves to your dedicated lessons folder
5. The auto_fetch script then picks up files from the lessons folder

## Option 3: Manual Rename

Just rename files yourself to match the pattern:
```
{Language}_Class_MM_DD_YYYY.{ext}
```

The skill will parse the date from `MM_DD_YYYY` at the end of the filename (before the extension).
