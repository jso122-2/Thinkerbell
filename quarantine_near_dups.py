#!/usr/bin/env python3
"""
Quarantine Near-Duplicate Files

This script:
1. Loads near duplicate pairs from dedup_results/near_duplicates.json
2. For pairs where one file is in train and the other is in val/test,
   moves the val/test file to synthetic_dataset/splits/quarantine/
3. Writes the quarantined file IDs to blocklist.json
4. Prints summary statistics of files moved from each split
"""

import json
import os
import shutil
from collections import defaultdict
import logging
import glob
from pathlib import Path

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)

# Paths - use consistent path handling
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(BASE_DIR, "Thinkerbell_template_pipeline")
NEAR_DUPS_FILE = os.path.join(BASE_DIR, "dedup_results", "near_duplicates.json")
QUARANTINE_DIR = os.path.join(TEMPLATE_DIR, "synthetic_dataset", "splits", "quarantine")
BLOCKLIST_FILE = os.path.join(BASE_DIR, "blocklist.json")

def ensure_dir_exists(dir_path):
    """Make sure directory exists, create if not"""
    if not os.path.exists(dir_path):
        os.makedirs(dir_path)
        logger.info(f"Created directory: {dir_path}")

def verify_quarantine():
    """Verify that files were moved to quarantine correctly"""
    logger.info("\n===== VERIFICATION =====")
    
    # Check if quarantine directory exists and count files
    if os.path.exists(QUARANTINE_DIR):
        quarantine_files = glob.glob(os.path.join(QUARANTINE_DIR, "*.json"))
        logger.info(f"Found {len(quarantine_files)} files in quarantine directory")
    else:
        logger.error(f"Quarantine directory not found: {QUARANTINE_DIR}")
        return
    
    # Check if blocklist exists and count entries
    if os.path.exists(BLOCKLIST_FILE):
        try:
            with open(BLOCKLIST_FILE, 'r', encoding='utf-8') as f:
                blocklist = json.load(f)
            logger.info(f"Found {len(blocklist)} entries in blocklist")
            
            # Check consistency between blocklist and quarantine directory
            blocklist_files = set(entry.get('file_id', '') + '.json' for entry in blocklist)
            quarantine_file_names = set(os.path.basename(path) for path in quarantine_files)
            
            if blocklist_files == quarantine_file_names:
                logger.info("✓ Blocklist and quarantine directory are consistent")
            else:
                missing_in_quarantine = blocklist_files - quarantine_file_names
                missing_in_blocklist = quarantine_file_names - blocklist_files
                
                if missing_in_quarantine:
                    logger.warning(f"! Files in blocklist but not in quarantine: {len(missing_in_quarantine)}")
                    for file_name in list(missing_in_quarantine)[:5]:  # Show first 5 only
                        logger.warning(f"  - {file_name}")
                
                if missing_in_blocklist:
                    logger.warning(f"! Files in quarantine but not in blocklist: {len(missing_in_blocklist)}")
                    for file_name in list(missing_in_blocklist)[:5]:  # Show first 5 only
                        logger.warning(f"  - {file_name}")
            
        except Exception as e:
            logger.error(f"Error verifying blocklist: {str(e)}")
    else:
        logger.warning(f"Blocklist file not found: {BLOCKLIST_FILE}")

def quarantine_near_duplicates():
    """Main function to quarantine near duplicates"""
    logger.info("\n===== QUARANTINING NEAR-DUPLICATES =====")
    
    # Check if near duplicates file exists
    if not os.path.exists(NEAR_DUPS_FILE):
        logger.error(f"Error: {NEAR_DUPS_FILE} not found!")
        return

    # Create quarantine directory if it doesn't exist
    ensure_dir_exists(QUARANTINE_DIR)
    
    # Load near duplicates file
    try:
        with open(NEAR_DUPS_FILE, 'r', encoding='utf-8') as f:
            near_duplicates = json.load(f)
        logger.info(f"Loaded {len(near_duplicates)} near-duplicate pairs from {NEAR_DUPS_FILE}")
    except json.JSONDecodeError:
        logger.error(f"Error: {NEAR_DUPS_FILE} is not a valid JSON file!")
        return
    except Exception as e:
        logger.error(f"Error loading {NEAR_DUPS_FILE}: {str(e)}")
        return
    
    # Track files to be moved
    files_to_move = []
    moved_counts = defaultdict(int)
    blocklist = []
    
    # Process each near-duplicate pair
    for pair in near_duplicates:
        # Extract the validation/test file path and split
        val_test_path = pair.get("val_test_path")
        val_test_split = pair.get("val_test_split")
        
        # Skip if any required field is missing
        if not val_test_path or not val_test_split:
            logger.warning("Skipping entry with missing fields")
            continue
            
        # Normalize path - make it relative to current directory
        val_test_path = os.path.normpath(val_test_path)
        
        # Only process if the file exists
        if not os.path.exists(val_test_path):
            logger.warning(f"File not found: {val_test_path}")
            continue
            
        # Add to files to move
        files_to_move.append((val_test_path, val_test_split))
    
    # Move files to quarantine
    for file_path, split in files_to_move:
        try:
            # Get file name without directory path
            file_name = os.path.basename(file_path)
            
            # Define target path in quarantine
            target_path = os.path.join(QUARANTINE_DIR, file_name)
            
            # Move the file
            shutil.move(file_path, target_path)
            
            # Update counts and blocklist
            moved_counts[split] += 1
            blocklist.append({
                "file_id": file_name.split('.')[0],  # Remove extension
                "original_path": file_path,
                "quarantine_path": target_path,
                "split": split
            })
            
            logger.info(f"Moved {file_path} to {target_path}")
            
        except FileNotFoundError:
            logger.warning(f"File not found (may have been moved already): {file_path}")
        except Exception as e:
            logger.error(f"Error moving {file_path}: {str(e)}")
    
    # Write blocklist to file
    if blocklist:
        with open(BLOCKLIST_FILE, 'w', encoding='utf-8') as f:
            json.dump(blocklist, f, indent=2)
        logger.info(f"Blocklist written to {BLOCKLIST_FILE} with {len(blocklist)} entries")
    else:
        logger.warning("No files moved, blocklist not created")
    
    # Print summary
    total_moved = sum(moved_counts.values())
    logger.info("\n===== QUARANTINE SUMMARY =====")
    logger.info(f"Total files moved to quarantine: {total_moved}")
    logger.info(f"Files moved from validation set: {moved_counts['val']}")
    logger.info(f"Files moved from test set: {moved_counts['test']}")
    
    # Verify the results
    verify_quarantine()

if __name__ == "__main__":
    quarantine_near_duplicates() 