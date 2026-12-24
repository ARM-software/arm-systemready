/** @file
 * Copyright (c) 2025-2026, Arm Limited or its affiliates. All rights reserved.
 * SPDX-License-Identifier : Apache-2.0

 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *  http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 **/
 
 #include <Uefi.h>
 #include <Library/UefiBootServicesTableLib.h>
 #include <Library/UefiLib.h>
 #include <Library/ShellCEntryLib.h>
 #include <Library/ShellLib.h>
 #include <Protocol/SimpleFileSystem.h>
 #include <Guid/FileInfo.h>
 #include <Library/MemoryAllocationLib.h>
 #include <Library/BaseLib.h>
 #include <Library/BaseMemoryLib.h>
 #include <Library/UefiBootServicesTableLib.h>
 #include <Library/PrintLib.h>
 #include <Library/DevicePathLib.h>
 #include <Library/UefiRuntimeServicesTableLib.h>
 
 #define MAX_KEY_VALUE_PAIRS 20
 #define MAX_LINE_LENGTH 256
 #define CONFIG_FILE_NAME L"\\acs_tests\\config\\acs_run_config.ini"
 
 // Structure to hold BSA configuration
 typedef struct {
     BOOLEAN BsaEnabled;
     CHAR16* BsaModules;
     CHAR16 *BsaLevel;
     CHAR16* BsaTests;
     CHAR16* BsaSkip;
     CHAR16* BsaVerbose;
 } BSA_CONFIG;

 // Structure to hold VBSA configuration
 typedef struct {
     BOOLEAN VbsaEnabled;
     CHAR16* VbsaModules;
     CHAR16 *VbsaLevel;
     CHAR16* VbsaTests;
     CHAR16* VbsaSkip;
     CHAR16* VbsaVerbose;
 } VBSA_CONFIG;
 
 // Structure to hold SBSA configuration
 typedef struct
 {
     BOOLEAN SbsaEnabled;
     CHAR16 *SbsaModules;
     CHAR16 *SbsaLevel;
     CHAR16 *SbsaTests;
     CHAR16 *SbsaSkip;
     CHAR16 *SbsaVerboseMode;
 } SBSA_CONFIG;
 
 // Structure to hold SCT configuration
 typedef struct
 {
     BOOLEAN Enabled;
     BOOLEAN SctUiMode;
     CHAR16 *SequenceFile;
 } SCT_CONFIG;
 
 typedef struct
 {
     BOOLEAN BbsrSctEnabled;
     CHAR16 *SequenceFile;
 } BBSR_SCT_CONFIG;
 
 typedef struct
 {
     BOOLEAN Enabled;
 } SCRT_CONFIG;
 
 EFI_STATUS ReadFileContent(IN EFI_FILE_PROTOCOL *File, OUT CHAR8 **Content, OUT UINTN *ContentSize);
 EFI_STATUS GetUserInput(OUT CHAR16 *Buffer, IN UINTN BufferSize);
 BSA_CONFIG *ParseBsaConfig(CHAR16 *ConfigFileContent);
 CHAR16 *GenerateBsaCommandString(BSA_CONFIG *BsaConfig);
 INTN EFIAPI run_bsa_logic(UINTN Argc, IN CHAR16 **Argv);
 VBSA_CONFIG *ParseVbsaConfig(CHAR16 *ConfigFileContent);
 CHAR16 *GenerateVbsaCommandString(VBSA_CONFIG *VbsaConfig);
 INTN EFIAPI run_vbsa_logic(UINTN Argc, IN CHAR16 **Argv);
 SCT_CONFIG *ParseSctConfig(CHAR16 *ConfigFileContent);
 CHAR16 *GenerateSctCommandString(SCT_CONFIG *SctConfig);
 INTN EFIAPI run_sct_logic(UINTN Argc, IN CHAR16 **Argv);
 SBSA_CONFIG *ParseSbsaConfig(CHAR16 *ConfigFileContent);
 CHAR16 *GenerateSbsaCommandString(SBSA_CONFIG *SbsaConfig);
 INTN EFIAPI run_sbsa_logic(UINTN Argc, IN CHAR16 **Argv);
 SCRT_CONFIG *ParseScrtConfig(CHAR16 *ConfigFileContent);
 CHAR16 *GenerateScrtCommandString(SCRT_CONFIG *ScrtConfig);
 INTN EFIAPI run_scrt_logic(UINTN Argc, IN CHAR16 **Argv);
 BBSR_SCT_CONFIG *ParseBbsrSctConfig(CHAR16 *ConfigFileContent);
CHAR16 *GenerateBbsrSctCommandString(BBSR_SCT_CONFIG *BbsrSctConfig);
INTN EFIAPI run_bbsr_sct_logic(UINTN Argc, IN CHAR16 **Argv);
 EFI_STATUS LocateConfigFile(EFI_FILE_HANDLE *Root, EFI_FILE_HANDLE *File);

 // INI option names and boolean values are case-insensitive; allow CRLF files.
 static BOOLEAN ConfigTextEquals(CONST CHAR16 *Value, CONST CHAR16 *Expected)
 {
     while (*Expected != L'\0' && CharToUpper(*Value) == CharToUpper(*Expected)) {
         ++Value;
         ++Expected;
     }
     while (*Value == L' ' || *Value == L'\t' || *Value == L'\r') {
         ++Value;
     }
     return *Expected == L'\0' && *Value == L'\0';
 }
 
 EFI_STATUS ReadFileContent(IN EFI_FILE_PROTOCOL *File, OUT CHAR8 **Content, OUT UINTN *ContentSize)
 {
     EFI_STATUS Status;
     EFI_FILE_INFO *FileInfo;
     UINTN FileInfoSize = SIZE_OF_EFI_FILE_INFO + 200;
 
     FileInfo = AllocateZeroPool(FileInfoSize);
     if (FileInfo == NULL)
     {
         Print(L"Failed to allocate FileInfo buffer\n");
         return EFI_OUT_OF_RESOURCES;
     }
 
     Status = File->GetInfo(File, &gEfiFileInfoGuid, &FileInfoSize, FileInfo);
     if (EFI_ERROR(Status))
     {
         Print(L"Error getting file info: %r\n", Status);
         FreePool(FileInfo);
         return Status;
     }
 
     *ContentSize = (UINTN)FileInfo->FileSize;
     *Content = AllocateZeroPool(*ContentSize + sizeof(CHAR8));
     if (*Content == NULL)
     {
         Print(L"Failed to allocate buffer\n");
         FreePool(FileInfo);
         return EFI_OUT_OF_RESOURCES;
     }
 
     Status = File->Read(File, ContentSize, *Content);
     if (EFI_ERROR(Status))
     {
         Print(L"Error reading file: %r\n", Status);
         FreePool(*Content);
         FreePool(FileInfo);
         return Status;
     }
 
     (*Content)[*ContentSize / sizeof(CHAR8)] = '\0';
 
     FreePool(FileInfo);
     return EFI_SUCCESS;
 }
 
 EFI_STATUS GetUserInput(OUT CHAR16 *Buffer, IN UINTN BufferSize)
 {
     EFI_STATUS Status;
     EFI_INPUT_KEY Key;
     UINTN Index = 0;
 
     while (Index < BufferSize - 1)
     {
         Status = gST->ConIn->ReadKeyStroke(gST->ConIn, &Key);
         if (EFI_ERROR(Status))
         {
             continue;
         }
 
         // Handle Enter key (finish input)
         if (Key.UnicodeChar == CHAR_CARRIAGE_RETURN)
         {
             break;
         }
 
         // Handle Backspace key
         if (Key.UnicodeChar == CHAR_BACKSPACE)
         {
             if (Index > 0)
             {
                 Index--;
                 Print(L"\b \b"); // Move cursor back, overwrite with space, move cursor back again
             }
             continue;
         }
 
         // Add character to buffer and display it
         Buffer[Index++] = Key.UnicodeChar;
         Print(L"%c", Key.UnicodeChar);
     }
 
     Buffer[Index] = L'\0'; // Null-terminate the string
     Print(L"\n");
     return EFI_SUCCESS;
 }
 
 EFI_STATUS EditConfig(IN UINTN Argc,IN CHAR16 **Argv)
 {
     EFI_STATUS Status;
     EFI_HANDLE *Handles;
     UINTN HandleCount = 0;
 
     // Get the number of handles that match the gEfiLoadedImageProtocolGuid protocol
     Status = gBS->LocateHandle(
         ByProtocol,
         &gEfiLoadedImageProtocolGuid,
         NULL,
         &HandleCount,
         NULL);
     if (EFI_ERROR(Status) && Status != EFI_BUFFER_TOO_SMALL)
     {
         Print(L"Failed to locate handles: %r\n", Status);
         return Status;
     }
 
     // Allocate memory for the handles
     Handles = (EFI_HANDLE *)AllocatePool(HandleCount * sizeof(EFI_HANDLE));
     if (Handles == NULL)
     {
         Print(L"Failed to allocate memory for handles\n");
         return EFI_OUT_OF_RESOURCES;
     }
 
     // Get the handles that match the gEfiLoadedImageProtocolGuid protocol
     Status = gBS->LocateHandle(
         ByProtocol,
         &gEfiLoadedImageProtocolGuid,
         NULL,
         &HandleCount,
         Handles);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to locate handles: %r\n", Status);
         FreePool(Handles);
         return Status;
     }
 
     // Execute the command only once
     if (HandleCount > 0)
     {
         Status = ShellExecute(&Handles[0],
                               L"edit \\acs_tests\\config\\acs_run_config.ini",
                               FALSE,
                               NULL,
                               &Status);
         if (EFI_ERROR(Status))
         {
             Print(L"Failed to execute shell command: %r\n", Status);
         }
         else
         {
             Print(L"Shell command executed successfully.\n");
         }
     }
 
     // Free the memory allocated for the handles
     FreePool(Handles);
 
     return Status;
 }
 
 BSA_CONFIG* ParseBsaConfig(CHAR16* ConfigFileContent) {
     BSA_CONFIG* BsaConfig = NULL;
     CHAR16* Line = ConfigFileContent;
     BOOLEAN bsaSection = FALSE;
 
     // Allocate memory for BSA config
     BsaConfig = AllocateZeroPool(sizeof(BSA_CONFIG));
     if (BsaConfig == NULL) {
         Print(L"Error: Unable to allocate memory for BSA config\n");
         return NULL;
     }
 
     // Initialize BSA config
     BsaConfig->BsaEnabled = FALSE;
     BsaConfig->BsaModules = NULL;
     BsaConfig->BsaLevel = NULL;
     BsaConfig->BsaTests = NULL;
     BsaConfig->BsaSkip = NULL;
     BsaConfig->BsaVerbose = NULL;
 
     // Split config file content into lines
     while (*Line != L'\0') {
         // Find the end of the current line
         CHAR16* EndOfLine = Line;
         while (*EndOfLine != L'\n' && *EndOfLine != L'\0') {
             EndOfLine++;
         }
 
         // Create a temporary string for the current line
         UINTN LineLength = (UINTN)(EndOfLine - Line);
         CHAR16* TempLine = AllocatePool((LineLength + 1) * sizeof(CHAR16));
         if (TempLine == NULL) {
             Print(L"Error: Unable to allocate memory for temporary line\n");
             return NULL;
         }
         StrnCpyS(TempLine, (LineLength + 1), Line, LineLength);
         TempLine[LineLength] = L'\0'; // Ensure null-termination
 
         // Check if line starts with [BSA]
         if (StrnCmp(TempLine, L"[BSA]", 5) == 0) {
             bsaSection = TRUE;
         }
 
         if (bsaSection) {
             // Remove leading and trailing whitespaces
             CHAR16* StartOfLine = TempLine;
             while (*StartOfLine == L' ' || *StartOfLine == L'\t') {
                 StartOfLine++;
             }
             CHAR16* EndOfTempLine = StartOfLine;
             while (*EndOfTempLine != L'\0') {
                 EndOfTempLine++;
             }
             EndOfTempLine--;
             while (EndOfTempLine > StartOfLine && (*EndOfTempLine == L' ' || *EndOfTempLine == L'\t')) {
                 *EndOfTempLine = L'\0';
                 EndOfTempLine--;
             }
 
             // SbsaSkip empty lines
             if (*StartOfLine == L'\0') {
                 FreePool(TempLine);
                 if (*EndOfLine != L'\0') {
                     Line = EndOfLine + 1;
                 } else {
                     Print(L"Error: Unexpected end of file...\n");
                     break;
                 }
                 continue;
             }
 
             // Split line into key-value pair
             CHAR16* EqualSign = StartOfLine;
             while (*EqualSign != L'=' && *EqualSign != L'\0') {
                 EqualSign++;
             }
 
             if (*EqualSign == L'=') {
                 CHAR16* Key = StartOfLine;
                 *EqualSign = L'\0'; // Null-terminate the Key string
                 CHAR16* Value = EqualSign + 1;
 
                 // Remove leading and trailing whitespaces from key and value
                 while (*Key == L' ' || *Key == L'\t') {
                     Key++;
                 }
                 CHAR16* EndOfKey = Key;
                 while (*EndOfKey != L'\0') {
                     EndOfKey++;
                 }
                 EndOfKey--;
                 while (EndOfKey > Key && (*EndOfKey == L' ' || *EndOfKey == L'\t')) {
                     *EndOfKey = L'\0';
                     EndOfKey--;
                 }
 
                 while (*Value == L' ' || *Value == L'\t') {
                     Value++;
                 }
                 if (*Value != L'\0') {
                     CHAR16* EndOfValue = Value;
                     while (*EndOfValue != L'\0') {
                         EndOfValue++;
                     }
                     EndOfValue--;
                     while (EndOfValue > Value && (*EndOfValue == L' ' || *EndOfValue == L'\t')) {
                         *EndOfValue = L'\0';
                         EndOfValue--;
                     }
                 }
 
                 // Handle key-value pairs
                 if (Value != NULL && *Value != L'\0') {
                     if (ConfigTextEquals(Key, L"automation_bsa_run")) {
                         if (ConfigTextEquals(Value, L"true")) {
                             BsaConfig->BsaEnabled = TRUE;
                         } else {
                             BsaConfig->BsaEnabled = FALSE;
                         }
                     } else if (StrnCmp(Key, L"bsa_modules", 11) == 0) {
                         BsaConfig->BsaModules = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (BsaConfig->BsaModules != NULL) {
                             StrCpyS(BsaConfig->BsaModules, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"bsa_level", 10) == 0) {
                         BsaConfig->BsaLevel = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (BsaConfig->BsaLevel != NULL) {
                             StrCpyS(BsaConfig->BsaLevel, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"bsa_select_rules", 9) == 0) {
                         BsaConfig->BsaTests = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (BsaConfig->BsaTests != NULL) {
                             StrCpyS(BsaConfig->BsaTests, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"bsa_skip_rules", 8) == 0) {
                         BsaConfig->BsaSkip = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (BsaConfig->BsaSkip != NULL) {
                             StrCpyS(BsaConfig->BsaSkip, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"bsa_verbose", 11) == 0) {
                         BsaConfig->BsaVerbose = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (BsaConfig->BsaVerbose != NULL) {
                             StrCpyS(BsaConfig->BsaVerbose, (StrLen(Value) + 1), Value);
                         }
                     }
                 }
             }
        }
        FreePool(TempLine);
         
 
         // Move to the next line
         if (*EndOfLine != L'\0') {
             Line = EndOfLine + 1;
         } else {
             Print(L"Error: Unexpected end of file...\n");
             break;
         }
     }
     return BsaConfig;
 }
 
 CHAR16* GenerateBsaCommandString(BSA_CONFIG* BsaConfig) {
     CHAR16* CommandString = NULL;
     UINTN CommandStringLength = 0;

     // Always generate commands if the command flag is passed to parser.efi
     if (1) {
         CommandStringLength = StrLen(L"bsa.efi") + 1; // Base command + null terminator
 
         if (BsaConfig->BsaModules != NULL && *BsaConfig->BsaModules != L'\0') {
             CommandStringLength += StrLen(L" -m ") + StrLen(BsaConfig->BsaModules);
         }
         if (BsaConfig->BsaLevel != NULL && *BsaConfig->BsaLevel != L'\0') {
             CommandStringLength += StrLen(L" -l ") + StrLen(BsaConfig->BsaLevel);
         }
         if (BsaConfig->BsaTests != NULL && *BsaConfig->BsaTests != L'\0') {
             CommandStringLength += StrLen(L" -t ") + StrLen(BsaConfig->BsaTests);
         }
         if (BsaConfig->BsaSkip != NULL && *BsaConfig->BsaSkip != L'\0') {
             CommandStringLength += StrLen(L" -skip ") + StrLen(BsaConfig->BsaSkip);
         }
         if (BsaConfig->BsaVerbose != NULL && *BsaConfig->BsaVerbose != L'\0') {
             CommandStringLength += StrLen(L" -v ") + StrLen(BsaConfig->BsaVerbose);
         }
 
         CommandString = AllocatePool(CommandStringLength * sizeof(CHAR16));
         if (CommandString == NULL) {
             Print(L"Error: Unable to allocate memory for command string\n");
             return NULL;
         }
 
 
         // Build the command string
         StrCpyS(CommandString, CommandStringLength, L"bsa.efi");
         if (BsaConfig->BsaModules != NULL && *BsaConfig->BsaModules != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -m ");
             StrCatS(CommandString, CommandStringLength, BsaConfig->BsaModules);
         }
         if (BsaConfig->BsaLevel != NULL && *BsaConfig->BsaLevel != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -l ");
             StrCatS(CommandString, CommandStringLength, BsaConfig->BsaLevel);
         }
         if (BsaConfig->BsaTests != NULL && *BsaConfig->BsaTests != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -t ");
             StrCatS(CommandString, CommandStringLength, BsaConfig->BsaTests);
         }
         if (BsaConfig->BsaSkip != NULL && *BsaConfig->BsaSkip != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -skip ");
             StrCatS(CommandString, CommandStringLength, BsaConfig->BsaSkip);
         }
         if (BsaConfig->BsaVerbose != NULL && *BsaConfig->BsaVerbose != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -v ");
             StrCatS(CommandString, CommandStringLength, BsaConfig->BsaVerbose);
         }
     }
 
     return CommandString;
 }
 
 INTN EFIAPI run_bsa_logic(UINTN Argc, IN CHAR16 **Argv) {
     EFI_STATUS Status;
     EFI_FILE_HANDLE Root = NULL, File = NULL;
     EFI_HANDLE *Handles = NULL;
     CHAR8 *Content = NULL;
     UINTN ContentSize = 0;
     CHAR16* ConfigFileContent = NULL;
     CHAR16* SetShellVariable = NULL;
 
     // Locate all the handles that support the Simple File System Protocol
    // Locate and open the config file
    Status = LocateConfigFile(&Root, &File);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to locate config file: %r\n", Status);
        return Status;
    }
     // Read the file content
     Status = ReadFileContent(File, &Content, &ContentSize);
     if (EFI_ERROR(Status)) {
         Print(L"Error reading file content: %r\n", Status);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         FreePool(Content);
         return Status;
     }
 
     // Convert ASCII content to Unicode
     ConfigFileContent = AllocateZeroPool((AsciiStrLen(Content) + 1) * sizeof(CHAR16));
     AsciiStrToUnicodeStrS(Content, ConfigFileContent, AsciiStrLen(Content) + 1);
 
     // Parse BSA configuration
     BSA_CONFIG* BsaConfig = ParseBsaConfig(ConfigFileContent);
     if (BsaConfig == NULL) {
         Print(L"Failed to parse BSA configuration\n");
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return EFI_OUT_OF_RESOURCES;
     }
 
     // Generate BSA command string
     CHAR16* BsaCommandString = GenerateBsaCommandString(BsaConfig);
     if (BsaCommandString == NULL) {
         Print(L"Failed to generate BSA command string\n");
         if (BsaConfig->BsaModules != NULL && *BsaConfig->BsaModules != L'\0') {
             FreePool(BsaConfig->BsaModules);
         }
         if (BsaConfig->BsaLevel != NULL && *BsaConfig->BsaLevel != L'\0') {
             FreePool(BsaConfig->BsaLevel);
         }
         if (BsaConfig->BsaTests != NULL && *BsaConfig->BsaTests != L'\0') {
             FreePool(BsaConfig->BsaTests);
         }
         if (BsaConfig->BsaSkip != NULL && *BsaConfig->BsaSkip != L'\0') {
             FreePool(BsaConfig->BsaSkip);
         }
         if (BsaConfig->BsaVerbose != NULL && *BsaConfig->BsaVerbose != L'\0') {
             FreePool(BsaConfig->BsaVerbose);
         }
         FreePool(BsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return EFI_OUT_OF_RESOURCES;
     }
 
     // Print the generated BSA command string
     Print(L"BSA Command String: %s\n", BsaCommandString);
     // Set BsaEnableDisable environment variable
     if (BsaConfig->BsaEnabled)
     {
        SetShellVariable = L"true";
     }
     else
     {
        SetShellVariable = L"false";
     }
     Status = ShellSetEnvironmentVariable(L"automation_bsa_run", SetShellVariable, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(BsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return (INTN)Status;
     }
     // Set the command string as an environment variable
     Status = ShellSetEnvironmentVariable(L"BsaCommand", BsaCommandString, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(BsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return (INTN)Status;
     }
     // Clean up
     //FreePool(BsaCommandString);
     if (BsaConfig->BsaModules != NULL && *BsaConfig->BsaModules != L'\0') {
         FreePool(BsaConfig->BsaModules);
     }
     if (BsaConfig->BsaLevel != NULL && *BsaConfig->BsaLevel != L'\0') {
         FreePool(BsaConfig->BsaLevel);
     }
     if (BsaConfig->BsaTests != NULL && *BsaConfig->BsaTests != L'\0') {
         FreePool(BsaConfig->BsaTests);
     }
     if (BsaConfig->BsaSkip != NULL && *BsaConfig->BsaSkip != L'\0') {
         FreePool(BsaConfig->BsaSkip);
     }
     if (BsaConfig->BsaVerbose != NULL && *BsaConfig->BsaVerbose != L'\0') {
         FreePool(BsaConfig->BsaVerbose);
     }
     FreePool(BsaConfig);
     FreePool(ConfigFileContent);
     FreePool(Content);
     File->Close(File);
     Root->Close(Root);
     FreePool(Handles);
 
     return EFI_SUCCESS;
 }
 
 VBSA_CONFIG* ParseVbsaConfig(CHAR16* ConfigFileContent) {
     VBSA_CONFIG* VbsaConfig = NULL;
     CHAR16* Line = ConfigFileContent;
     BOOLEAN vbsaSection = FALSE;

     // Allocate memory for VBSA config
     VbsaConfig = AllocateZeroPool(sizeof(VBSA_CONFIG));
     if (VbsaConfig == NULL) {
         Print(L"Error: Unable to allocate memory for VBSA config\n");
         return NULL;
     }

     // Initialize VBSA config
     VbsaConfig->VbsaEnabled = FALSE;
     VbsaConfig->VbsaModules = NULL;
     VbsaConfig->VbsaLevel = NULL;
     VbsaConfig->VbsaTests = NULL;
     VbsaConfig->VbsaSkip = NULL;
     VbsaConfig->VbsaVerbose = NULL;

     // Split config file content into lines
     while (*Line != L'\0') {
         // Find the end of the current line
         CHAR16* EndOfLine = Line;
         while (*EndOfLine != L'\n' && *EndOfLine != L'\0') {
             EndOfLine++;
         }

         // Create a temporary string for the current line
         UINTN LineLength = (UINTN)(EndOfLine - Line);
         CHAR16* TempLine = AllocatePool((LineLength + 1) * sizeof(CHAR16));
         if (TempLine == NULL) {
             Print(L"Error: Unable to allocate memory for temporary line\n");
             return NULL;
         }
         StrnCpyS(TempLine, (LineLength + 1), Line, LineLength);
         TempLine[LineLength] = L'\0'; // Ensure null-termination

         // Check if line starts with [VBSA]
         if (StrnCmp(TempLine, L"[VBSA]", 6) == 0) {
             vbsaSection = TRUE;
         } else if (vbsaSection && TempLine[0] == L'[') {
             FreePool(TempLine);
             break;
         }

         if (vbsaSection) {
             // Remove leading and trailing whitespaces
             CHAR16* StartOfLine = TempLine;
             while (*StartOfLine == L' ' || *StartOfLine == L'\t') {
                 StartOfLine++;
             }

             // Skip empty lines before decrementing EndOfTempLine
             if (*StartOfLine == L'\0') {
                 FreePool(TempLine);
                 if (*EndOfLine != L'\0') {
                     Line = EndOfLine + 1;
                 } else {
                     Print(L"Error: Unexpected end of file...\n");
                     break;
                 }
                 continue;
             }

             CHAR16* EndOfTempLine = StartOfLine;
             while (*EndOfTempLine != L'\0') {
                 EndOfTempLine++;
             }
             EndOfTempLine--;
             while (EndOfTempLine > StartOfLine && (*EndOfTempLine == L' ' || *EndOfTempLine == L'\t')) {
                 *EndOfTempLine = L'\0';
                 EndOfTempLine--;
             }

             // Split line into key-value pair
             CHAR16* EqualSign = StartOfLine;
             while (*EqualSign != L'=' && *EqualSign != L'\0') {
                 EqualSign++;
             }

             if (*EqualSign == L'=') {
                 CHAR16* Key = StartOfLine;
                 *EqualSign = L'\0'; // Null-terminate the Key string
                 CHAR16* Value = EqualSign + 1;

                 // Remove leading and trailing whitespaces from key and value
                 while (*Key == L' ' || *Key == L'\t') {
                     Key++;
                 }
                 CHAR16* EndOfKey = Key;
                 while (*EndOfKey != L'\0') {
                     EndOfKey++;
                 }
                 EndOfKey--;
                 while (EndOfKey > Key && (*EndOfKey == L' ' || *EndOfKey == L'\t')) {
                     *EndOfKey = L'\0';
                     EndOfKey--;
                 }

                 while (*Value == L' ' || *Value == L'\t') {
                     Value++;
                 }
                 if (*Value != L'\0') {
                     CHAR16* EndOfValue = Value;
                     while (*EndOfValue != L'\0') {
                         EndOfValue++;
                     }
                     EndOfValue--;
                     while (EndOfValue > Value && (*EndOfValue == L' ' || *EndOfValue == L'\t')) {
                         *EndOfValue = L'\0';
                         EndOfValue--;
                     }
                 }

                 // Handle key-value pairs
                 if (Value != NULL && *Value != L'\0') {
                     if (ConfigTextEquals(Key, L"automation_vbsa_run")) {
                         if (ConfigTextEquals(Value, L"true")) {
                             VbsaConfig->VbsaEnabled = TRUE;
                         } else {
                             VbsaConfig->VbsaEnabled = FALSE;
                         }
                     } else if (StrnCmp(Key, L"vbsa_modules", 12) == 0) {
                         VbsaConfig->VbsaModules = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (VbsaConfig->VbsaModules != NULL) {
                             StrCpyS(VbsaConfig->VbsaModules, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"vbsa_level", 11) == 0) {
                         VbsaConfig->VbsaLevel = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (VbsaConfig->VbsaLevel != NULL) {
                             StrCpyS(VbsaConfig->VbsaLevel, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"vbsa_select_rules", 17) == 0) {
                         VbsaConfig->VbsaTests = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (VbsaConfig->VbsaTests != NULL) {
                             StrCpyS(VbsaConfig->VbsaTests, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"vbsa_skip_rules", 15) == 0) {
                         VbsaConfig->VbsaSkip = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (VbsaConfig->VbsaSkip != NULL) {
                             StrCpyS(VbsaConfig->VbsaSkip, (StrLen(Value) + 1), Value);
                         }
                     } else if (StrnCmp(Key, L"vbsa_verbose", 12) == 0) {
                         VbsaConfig->VbsaVerbose = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (VbsaConfig->VbsaVerbose != NULL) {
                             StrCpyS(VbsaConfig->VbsaVerbose, (StrLen(Value) + 1), Value);
                         }
                     }
                 }
             }
        }
        FreePool(TempLine);


         // Move to the next line
         if (*EndOfLine != L'\0') {
             Line = EndOfLine + 1;
         } else {
             Print(L"Error: Unexpected end of file...\n");
             break;
         }
     }
     return VbsaConfig;
 }

 CHAR16* GenerateVbsaCommandString(VBSA_CONFIG* VbsaConfig) {
     CHAR16* CommandString = NULL;
     UINTN CommandStringLength = 0;

     CommandStringLength = StrLen(L"vbsa.efi") + 1; // Base command + null terminator

     if (VbsaConfig->VbsaModules != NULL && *VbsaConfig->VbsaModules != L'\0') {
         CommandStringLength += StrLen(L" -m ") + StrLen(VbsaConfig->VbsaModules);
     }
     if (VbsaConfig->VbsaLevel != NULL && *VbsaConfig->VbsaLevel != L'\0') {
         CommandStringLength += StrLen(L" -l ") + StrLen(VbsaConfig->VbsaLevel);
     }
     if (VbsaConfig->VbsaTests != NULL && *VbsaConfig->VbsaTests != L'\0') {
         CommandStringLength += StrLen(L" -r ") + StrLen(VbsaConfig->VbsaTests);
     }
     if (VbsaConfig->VbsaSkip != NULL && *VbsaConfig->VbsaSkip != L'\0') {
         CommandStringLength += StrLen(L" -skip ") + StrLen(VbsaConfig->VbsaSkip);
     }
     if (VbsaConfig->VbsaVerbose != NULL && *VbsaConfig->VbsaVerbose != L'\0') {
         CommandStringLength += StrLen(L" -v ") + StrLen(VbsaConfig->VbsaVerbose);
     }

     CommandString = AllocatePool(CommandStringLength * sizeof(CHAR16));
     if (CommandString == NULL) {
         Print(L"Error: Unable to allocate memory for command string\n");
         return NULL;
     }


     // Build the command string
     StrCpyS(CommandString, CommandStringLength, L"vbsa.efi");
     if (VbsaConfig->VbsaModules != NULL && *VbsaConfig->VbsaModules != L'\0') {
         StrCatS(CommandString, CommandStringLength, L" -m ");
         StrCatS(CommandString, CommandStringLength, VbsaConfig->VbsaModules);
     }
     if (VbsaConfig->VbsaLevel != NULL && *VbsaConfig->VbsaLevel != L'\0') {
         StrCatS(CommandString, CommandStringLength, L" -l ");
         StrCatS(CommandString, CommandStringLength, VbsaConfig->VbsaLevel);
     }
     if (VbsaConfig->VbsaTests != NULL && *VbsaConfig->VbsaTests != L'\0') {
         StrCatS(CommandString, CommandStringLength, L" -r ");
         StrCatS(CommandString, CommandStringLength, VbsaConfig->VbsaTests);
     }
     if (VbsaConfig->VbsaSkip != NULL && *VbsaConfig->VbsaSkip != L'\0') {
         StrCatS(CommandString, CommandStringLength, L" -skip ");
         StrCatS(CommandString, CommandStringLength, VbsaConfig->VbsaSkip);
     }
     if (VbsaConfig->VbsaVerbose != NULL && *VbsaConfig->VbsaVerbose != L'\0') {
         StrCatS(CommandString, CommandStringLength, L" -v ");
         StrCatS(CommandString, CommandStringLength, VbsaConfig->VbsaVerbose);
     }

     return CommandString;
 }

 INTN EFIAPI run_vbsa_logic(UINTN Argc, IN CHAR16 **Argv) {
     EFI_STATUS Status;
     EFI_FILE_HANDLE Root = NULL, File = NULL;
     CHAR8 *Content = NULL;
     UINTN ContentSize = 0;
     CHAR16* ConfigFileContent = NULL;
     CHAR16* SetShellVariable = NULL;

     // Locate all the handles that support the Simple File System Protocol
    // Locate and open the config file
    Status = LocateConfigFile(&Root, &File);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to locate config file: %r\n", Status);
        return Status;
    }
     // Read the file content
     Status = ReadFileContent(File, &Content, &ContentSize);
     if (EFI_ERROR(Status)) {
         Print(L"Error reading file content: %r\n", Status);
         File->Close(File);
         Root->Close(Root);
         FreePool(Content);
         return Status;
     }

     // Convert ASCII content to Unicode
     ConfigFileContent = AllocateZeroPool((AsciiStrLen(Content) + 1) * sizeof(CHAR16));
     if (ConfigFileContent == NULL) {
         Print(L"Error: Unable to allocate memory for config file content\n");
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         return EFI_OUT_OF_RESOURCES;
     }
     AsciiStrToUnicodeStrS(Content, ConfigFileContent, AsciiStrLen(Content) + 1);

     // Parse VBSA configuration
     VBSA_CONFIG* VbsaConfig = ParseVbsaConfig(ConfigFileContent);
     if (VbsaConfig == NULL) {
         Print(L"Failed to parse VBSA configuration\n");
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         return EFI_OUT_OF_RESOURCES;
     }

     // Generate VBSA command string
     CHAR16* VbsaCommandString = GenerateVbsaCommandString(VbsaConfig);
     if (VbsaCommandString == NULL) {
         Print(L"Failed to generate VBSA command string\n");
         if (VbsaConfig->VbsaModules != NULL && *VbsaConfig->VbsaModules != L'\0') {
             FreePool(VbsaConfig->VbsaModules);
         }
         if (VbsaConfig->VbsaLevel != NULL && *VbsaConfig->VbsaLevel != L'\0') {
             FreePool(VbsaConfig->VbsaLevel);
         }
         if (VbsaConfig->VbsaTests != NULL && *VbsaConfig->VbsaTests != L'\0') {
             FreePool(VbsaConfig->VbsaTests);
         }
         if (VbsaConfig->VbsaSkip != NULL && *VbsaConfig->VbsaSkip != L'\0') {
             FreePool(VbsaConfig->VbsaSkip);
         }
         if (VbsaConfig->VbsaVerbose != NULL && *VbsaConfig->VbsaVerbose != L'\0') {
             FreePool(VbsaConfig->VbsaVerbose);
         }
         FreePool(VbsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         return EFI_OUT_OF_RESOURCES;
     }

     // Print the generated VBSA command string
     if (VbsaConfig->VbsaEnabled) {
         Print(L"VBSA Command String: %s\n", VbsaCommandString);
     }
     // Set VbsaEnableDisable environment variable
     if (VbsaConfig->VbsaEnabled)
     {
        SetShellVariable = L"true";
     }
     else
     {
        SetShellVariable = L"false";
     }
     Status = ShellSetEnvironmentVariable(L"automation_vbsa_run", SetShellVariable, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(VbsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         return (INTN)Status;
     }
     // Set the command string as an environment variable
     Status = ShellSetEnvironmentVariable(L"VbsaCommand", VbsaCommandString, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(VbsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         return (INTN)Status;
     }
     // Clean up
     //FreePool(VbsaCommandString);
     if (VbsaConfig->VbsaModules != NULL && *VbsaConfig->VbsaModules != L'\0') {
         FreePool(VbsaConfig->VbsaModules);
     }
     if (VbsaConfig->VbsaLevel != NULL && *VbsaConfig->VbsaLevel != L'\0') {
         FreePool(VbsaConfig->VbsaLevel);
     }
     if (VbsaConfig->VbsaTests != NULL && *VbsaConfig->VbsaTests != L'\0') {
         FreePool(VbsaConfig->VbsaTests);
     }
     if (VbsaConfig->VbsaSkip != NULL && *VbsaConfig->VbsaSkip != L'\0') {
         FreePool(VbsaConfig->VbsaSkip);
     }
     if (VbsaConfig->VbsaVerbose != NULL && *VbsaConfig->VbsaVerbose != L'\0') {
         FreePool(VbsaConfig->VbsaVerbose);
     }
     FreePool(VbsaConfig);
     FreePool(ConfigFileContent);
     FreePool(Content);
     File->Close(File);
     Root->Close(Root);

     return EFI_SUCCESS;
 }

 INTN EFIAPI run_sbsa_logic(UINTN Argc, IN CHAR16 **Argv)
 {
     EFI_STATUS Status;
     EFI_FILE_HANDLE Root = NULL, File = NULL;
     EFI_HANDLE *Handles = NULL;
     CHAR8 *Content = NULL;
     UINTN ContentSize = 0;
     CHAR16 *ConfigFileContent = NULL;
     CHAR16 *SetShellVariable = NULL;
 
    // Locate and open the config file
    Status = LocateConfigFile(&Root, &File);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to locate config file: %r\n", Status);
        return Status;
    }
 
     // Read the file content
     Status = ReadFileContent(File, &Content, &ContentSize);
     if (EFI_ERROR(Status))
     {
         Print(L"Error reading file content: %r\n", Status);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         FreePool(Content);
         return Status;
     }
 
     // Convert ASCII content to Unicode
     ConfigFileContent = AllocateZeroPool((AsciiStrLen(Content) + 1) * sizeof(CHAR16));
     AsciiStrToUnicodeStrS(Content, ConfigFileContent, AsciiStrLen(Content) + 1);
 
     // Parse SBSA configuration
     SBSA_CONFIG *SbsaConfig = ParseSbsaConfig(ConfigFileContent);
     if (SbsaConfig == NULL)
     {
         Print(L"Failed to parse SBSA configuration\n");
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return EFI_OUT_OF_RESOURCES;
     }
 
     // Generate SBSA command string
     CHAR16 *SbsaCommandString = GenerateSbsaCommandString(SbsaConfig);
     if (SbsaCommandString == NULL)
     {
         Print(L"Failed to generate SBSA command string\n");
         if (SbsaConfig->SbsaModules != NULL && *SbsaConfig->SbsaModules != L'\0') {
             FreePool(SbsaConfig->SbsaModules);
         }
         if (SbsaConfig->SbsaLevel != NULL && *SbsaConfig->SbsaLevel != L'\0') {
             FreePool(SbsaConfig->SbsaLevel);
         }
         if (SbsaConfig->SbsaTests != NULL && *SbsaConfig->SbsaTests != L'\0') {
             FreePool(SbsaConfig->SbsaTests);
         }
         if (SbsaConfig->SbsaSkip != NULL && *SbsaConfig->SbsaSkip != L'\0') {
             FreePool(SbsaConfig->SbsaSkip);
         }
         if (SbsaConfig->SbsaVerboseMode != NULL && *SbsaConfig->SbsaVerboseMode != L'\0') {
             FreePool(SbsaConfig->SbsaVerboseMode);
         }
         FreePool(SbsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return EFI_OUT_OF_RESOURCES;
     }
 
     // Print the generated SBSA command string
     Print(L"SBSA Command String: %s\n", SbsaCommandString);
 
     // Set SbsaEnableDisable environment variable
     if (SbsaConfig->SbsaEnabled)
     {
        SetShellVariable = L"true";
     }
     else
     {
        SetShellVariable = L"false";
     }
     Status = ShellSetEnvironmentVariable(L"automation_sbsa_run",SetShellVariable, TRUE);
 
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(SbsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return (INTN)Status;
     }

     // Set the command string as an environment variable
     Status = ShellSetEnvironmentVariable(L"SbsaCommand", SbsaCommandString, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(SbsaConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return (INTN)Status;
     }
 
     // Clean up
     //FreePool(SbsaCommandString);
     if (SbsaConfig->SbsaModules != NULL && *SbsaConfig->SbsaModules != L'\0') {
         FreePool(SbsaConfig->SbsaModules);
     }
     if (SbsaConfig->SbsaLevel != NULL && *SbsaConfig->SbsaLevel != L'\0') {
         FreePool(SbsaConfig->SbsaLevel);
     }
     if (SbsaConfig->SbsaTests != NULL && *SbsaConfig->SbsaTests != L'\0') {
         FreePool(SbsaConfig->SbsaTests);
     }
     if (SbsaConfig->SbsaSkip != NULL && *SbsaConfig->SbsaSkip != L'\0') {
         FreePool(SbsaConfig->SbsaSkip);
     }
     if (SbsaConfig->SbsaVerboseMode != NULL && *SbsaConfig->SbsaVerboseMode != L'\0') {
         FreePool(SbsaConfig->SbsaVerboseMode);
     }
     FreePool(SbsaConfig);
     FreePool(ConfigFileContent);
     FreePool(Content);
     File->Close(File);
     Root->Close(Root);
     FreePool(Handles);
 
     return EFI_SUCCESS;
 }
 
 SBSA_CONFIG *ParseSbsaConfig(CHAR16 *ConfigFileContent)
 {
     SBSA_CONFIG *SbsaConfig = NULL;
     CHAR16 *Line = ConfigFileContent;
     BOOLEAN sbsaSection = FALSE;
 
     // Allocate memory for SBSA config
     SbsaConfig = AllocateZeroPool(sizeof(SBSA_CONFIG));
     if (SbsaConfig == NULL)
     {
         Print(L"Error: Unable to allocate memory for SBSA config\n");
         return NULL;
     }
 
     // Initialize SBSA config
     SbsaConfig->SbsaEnabled = FALSE;
     SbsaConfig->SbsaModules = NULL;
     SbsaConfig->SbsaLevel = NULL;
     SbsaConfig->SbsaTests = NULL;
     SbsaConfig->SbsaSkip = NULL;
     SbsaConfig->SbsaVerboseMode = NULL;
 
     // Split config file content into lines
     while (*Line != L'\0')
     {
         // Find the end of the current line
         CHAR16 *EndOfLine = Line;
         while (*EndOfLine != L'\n' && *EndOfLine != L'\0')
         {
             EndOfLine++;
         }
 
         // Create a temporary string for the current line
         UINTN LineLength = (UINTN)(EndOfLine - Line);
         CHAR16 *TempLine = AllocatePool((LineLength + 1) * sizeof(CHAR16));
         if (TempLine == NULL)
         {
             Print(L"Error: Unable to allocate memory for temporary line\n");
             return NULL;
         }
         StrnCpyS(TempLine, (LineLength + 1), Line, LineLength);
         TempLine[LineLength] = L'\0'; // Ensure null-termination
 
         // Check if line starts with [SBSA]
         if (StrnCmp(TempLine, L"[SBSA]", 6) == 0)
         {
             sbsaSection = TRUE;
         }
 
         if (sbsaSection)
         {
             // Remove leading and trailing whitespaces
             CHAR16 *StartOfLine = TempLine;
             while ((*StartOfLine == L' ') || (*StartOfLine == L'\t'))
             {
                 StartOfLine++;
             }
             CHAR16 *EndOfTempLine = StartOfLine;
             while (*EndOfTempLine != L'\0')
             {
                 EndOfTempLine++;
             }
             EndOfTempLine--;
             while ((EndOfTempLine > StartOfLine) && ((*EndOfTempLine == L' ') || (*EndOfTempLine == L'\t')))
             {
                 *EndOfTempLine = L'\0';
                 EndOfTempLine--;
             }
 
             // SbsaSkip empty lines
             if (*StartOfLine == L'\0')
             {
                 FreePool(TempLine);
                 if (*EndOfLine != L'\0')
                 {
                     Line = EndOfLine + 1;
                 }
                 else
                 {
                     Print(L"Error: Unexpected end of file...\n");
                     break;
                 }
                 continue;
             }
 
             // Split line into key-value pair
             CHAR16 *EqualSign = StartOfLine;
             while (*EqualSign != L'=' && *EqualSign != L'\0')
             {
                 EqualSign++;
             }
 
             if (*EqualSign == L'=')
             {
                 CHAR16 *Key = StartOfLine;
                 *EqualSign = L'\0'; // Null-terminate the Key string
                 CHAR16 *Value = EqualSign + 1;
 
                 // Remove leading and trailing whitespaces from key and value
                 while (*Value == L' ' || *Value == L'\t')
                 {
                     Value++;
                 }
                 CHAR16 *EndOfValue = Value;
                 while (*EndOfValue != L'\0')
                 {
                     EndOfValue++;
                 }
                 EndOfValue--;
                 while (EndOfValue > Value && (*EndOfValue == L' ' || *EndOfValue == L'\t'))
                 {
                     *EndOfValue = L'\0';
                     EndOfValue--;
                 }
 
                 // Handle key-value pairs
                 if (Value != NULL && *Value != L'\0')
                 {
                     if (ConfigTextEquals(Key, L"automation_sbsa_run"))
                     {
                         if (ConfigTextEquals(Value, L"true"))
                         {
                             SbsaConfig->SbsaEnabled = TRUE;
                         }
                         else
                         {
                             SbsaConfig->SbsaEnabled = FALSE;
                         }
                     }
                     else if (StrnCmp(Key, L"sbsa_modules", 12) == 0)
                     {
                         SbsaConfig->SbsaModules = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (SbsaConfig->SbsaModules != NULL)
                         {
                             StrCpyS(SbsaConfig->SbsaModules, (StrLen(Value) + 1), Value);
                         }
                     }
                     else if (StrnCmp(Key, L"sbsa_level", 10) == 0)
                     {
                         SbsaConfig->SbsaLevel = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (SbsaConfig->SbsaLevel != NULL)
                         {
                             StrCpyS(SbsaConfig->SbsaLevel, (StrLen(Value) + 1), Value);
                         }
                     }
                     else if (StrnCmp(Key, L"sbsa_select_rules", 10) == 0)
                     {
                         SbsaConfig->SbsaTests = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (SbsaConfig->SbsaTests != NULL)
                         {
                             StrCpyS(SbsaConfig->SbsaTests, (StrLen(Value) + 1), Value);
                         }
                     }
                     else if (StrnCmp(Key, L"sbsa_skip_rules", 9) == 0)
                     {
                         SbsaConfig->SbsaSkip = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (SbsaConfig->SbsaSkip != NULL)
                         {
                             StrCpyS(SbsaConfig->SbsaSkip, (StrLen(Value) + 1), Value);
                         }
                     }
                     else if (StrnCmp(Key, L"sbsa_verbose", 12) == 0)
                     {
                         SbsaConfig->SbsaVerboseMode = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (SbsaConfig->SbsaVerboseMode != NULL)
                         {
                             StrCpyS(SbsaConfig->SbsaVerboseMode, (StrLen(Value) + 1), Value);
                         }
                     }
                 }
             }
         }
        FreePool(TempLine);
 
         // Move to the next line
         if (*EndOfLine != L'\0')
         {
             Line = EndOfLine + 1;
         }
         else
         {
             Print(L"Error: Unexpected end of file...\n");
             break;
         }
     }
 
     return SbsaConfig;
 }
 
 CHAR16 *GenerateSbsaCommandString(SBSA_CONFIG *SbsaConfig)
 {
     CHAR16 *CommandString = NULL;
     UINTN CommandStringLength = 0;
 
     /* generate sbsa command always when -sbsa option is passed */
     if (1)
     {
 
         CommandStringLength = StrLen(L"sbsa.efi") + 1;
         if (SbsaConfig->SbsaModules != NULL && *SbsaConfig->SbsaModules != L'\0') {
             CommandStringLength += StrLen(L" -m ") + StrLen(SbsaConfig->SbsaModules);
         }
         if (SbsaConfig->SbsaLevel != NULL && *SbsaConfig->SbsaLevel != L'\0') {
             CommandStringLength += StrLen(L" -l ") + StrLen(SbsaConfig->SbsaLevel);
         }
         if (SbsaConfig->SbsaTests != NULL && *SbsaConfig->SbsaTests != L'\0') {
             CommandStringLength += StrLen(L" -t ") + StrLen(SbsaConfig->SbsaTests);
         }
         if (SbsaConfig->SbsaSkip != NULL && *SbsaConfig->SbsaSkip != L'\0') {
             CommandStringLength += StrLen(L" -skip ") + StrLen(SbsaConfig->SbsaSkip);
         }
         if (SbsaConfig->SbsaVerboseMode != NULL && *SbsaConfig->SbsaVerboseMode != L'\0') {
             CommandStringLength += StrLen(L" -v ") + StrLen(SbsaConfig->SbsaVerboseMode);
         }
 
         CommandString = AllocatePool(CommandStringLength * sizeof(CHAR16));
         if (CommandString == NULL)
         {
             return NULL;
         }
 
         StrCpyS(CommandString, CommandStringLength, L"sbsa.efi");
         if (SbsaConfig->SbsaModules != NULL && *SbsaConfig->SbsaModules != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -m ");
             StrCatS(CommandString, CommandStringLength, SbsaConfig->SbsaModules);
         }
         if (SbsaConfig->SbsaLevel != NULL && *SbsaConfig->SbsaLevel != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -l ");
             StrCatS(CommandString, CommandStringLength, SbsaConfig->SbsaLevel);
         }
         if (SbsaConfig->SbsaTests != NULL && *SbsaConfig->SbsaTests != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -t ");
             StrCatS(CommandString, CommandStringLength, SbsaConfig->SbsaTests);
         }
         if (SbsaConfig->SbsaSkip != NULL && *SbsaConfig->SbsaSkip != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -skip ");
             StrCatS(CommandString, CommandStringLength, SbsaConfig->SbsaSkip);
         }
         if (SbsaConfig->SbsaVerboseMode != NULL && *SbsaConfig->SbsaVerboseMode != L'\0') {
             StrCatS(CommandString, CommandStringLength, L" -v ");
             StrCatS(CommandString, CommandStringLength, SbsaConfig->SbsaVerboseMode);
         }
     }
 
     return CommandString;
 }
 
 SCT_CONFIG *ParseSctConfig(CHAR16 *ConfigFileContent){
     SCT_CONFIG *SctConfig = NULL;
     CHAR16 *Line = ConfigFileContent;
     BOOLEAN sctSection = FALSE;
 
     // Allocate memory for SCT config
     SctConfig = AllocateZeroPool(sizeof(SCT_CONFIG));
     if (SctConfig == NULL)
     {
         Print(L"Error: Unable to allocate memory for SCT config\n");
         return NULL;
     }
 
     // Initialize SCT config
     SctConfig->Enabled = FALSE;
     SctConfig->SequenceFile = NULL;
     SctConfig->SctUiMode = FALSE;
 
     // Split config file content into lines
     while (*Line != L'\0')
     {
         // Find the end of the current line
         CHAR16 *EndOfLine = Line;
         while (*EndOfLine != L'\n' && *EndOfLine != L'\0')
         {
             EndOfLine++;
         }
 
         // Create a temporary string for the current line
         UINTN LineLength = (UINTN)(EndOfLine - Line);
         CHAR16 *TempLine = AllocatePool((LineLength + 1) * sizeof(CHAR16));
         if (TempLine == NULL)
         {
             Print(L"Error: Unable to allocate memory for temporary line\n");
             return NULL;
         }
         StrnCpyS(TempLine, (LineLength + 1), Line, LineLength);
         TempLine[LineLength] = L'\0'; // Ensure null-termination
 
         // Check if line starts with [SCT]
         if (StrnCmp(TempLine, L"[SCT]", 5) == 0)
         {
             sctSection = TRUE;
         }
 
         if (sctSection)
         {
             // Remove leading and trailing whitespaces
             CHAR16 *StartOfLine = TempLine;
             while ((*StartOfLine == L' ') || (*StartOfLine == L'\t'))
             {
                 StartOfLine++;
             }
             CHAR16 *EndOfTempLine = StartOfLine;
             while (*EndOfTempLine != L'\0')
             {
                 EndOfTempLine++;
             }
             EndOfTempLine--;
             while ((EndOfTempLine > StartOfLine) && ((*EndOfTempLine == L' ') || (*EndOfTempLine == L'\t')))
             {
                 *EndOfTempLine = L'\0';
                 EndOfTempLine--;
             }
 
             // SbsaSkip empty lines
             if (*StartOfLine == L'\0')
             {
                 FreePool(TempLine);
                 if (*EndOfLine != L'\0')
                 {
                     Line = EndOfLine + 1;
                 }
                 else
                 {
                     Print(L"Error: Unexpected end of file...\n");
                     break;
                 }
                 continue;
             }
 
             // Split line into key-value pair
             CHAR16 *EqualSign = StartOfLine;
             while (*EqualSign != L'=' && *EqualSign != L'\0')
             {
                 EqualSign++;
             }
 
             if (*EqualSign == L'=')
             {
                 CHAR16 *Key = StartOfLine;
                 *EqualSign = L'\0'; // Null-terminate the Key string
                 CHAR16 *Value = EqualSign + 1;
 
                 // Remove leading and trailing whitespaces from key and value
                 CHAR16 *EndOfKey = Key;
                 while (*EndOfKey != L'\0')
                 {
                     EndOfKey++;
                 }
                 EndOfKey--;
                 while ((EndOfKey > Key) && ((*EndOfKey == L' ') || (*EndOfKey == L'\t')))
                 {
                     *EndOfKey = L'\0';
                     EndOfKey--;
                 }
 
                 CHAR16 *EndOfValue = Value;
                 while (*EndOfValue != L'\0')
                 {
                     EndOfValue++;
                 }
                 EndOfValue--; // Point to the last character of the string
 
                 while ((*Value == L' ') || (*Value == L'\t'))
                 {
                     Value++;
                 }
 
                 while ((EndOfValue > Value) && ((*EndOfValue == L' ') || (*EndOfValue == L'\t')))
                 {
                     *EndOfValue = L'\0';
                     EndOfValue--;
                 }
 
                 // Handle key-value pairs
                 if (Value != NULL && *Value != L'\0')
                 {
                     if (ConfigTextEquals(Key, L"automation_sct_run"))
                     {
                         if (ConfigTextEquals(Value, L"true"))
                         {
                             SctConfig->Enabled = TRUE;
                         }
                         else
                         {
                             SctConfig->Enabled = FALSE;
                         }
                     }
                     else if (StrnCmp(Key, L"sct_sequence_file", 17) == 0)
                     {
                         SctConfig->SequenceFile = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                         if (SctConfig->SequenceFile != NULL)
                         {
                             StrCpyS(SctConfig->SequenceFile, (StrLen(Value) + 1), Value);
                         }
                     }
                     else if (StrnCmp(Key, L"sct_ui_mode", 11) == 0)
                     {
                         if (StrnCmp(Value, L"true", 4) == 0)
                         {
                             SctConfig->SctUiMode = TRUE;
                         }
                         else
                         {
                             SctConfig->SctUiMode = FALSE;
                         }
                     }
                 }
             }
         }
        FreePool(TempLine);
         // Move to the next line
         if (*EndOfLine != L'\0')
         {
             Line = EndOfLine + 1;
         }
         else
         {
             Print(L"Error: Unexpected end of file...\n");
             break;
         }
     }
     return SctConfig;
 }
 
 // A minimal Custom INI need not contain sequence files for disabled suites.
 static EFI_STATUS NoSctSequence(BOOLEAN Enabled, CONST CHAR16 *RunFlag, CONST CHAR16 *Command)
 {
     EFI_STATUS Status = ShellSetEnvironmentVariable(RunFlag, L"false", TRUE);
     if (EFI_ERROR(Status)) {
         return Status;
     }
     if (ShellGetEnvironmentVariable(Command) != NULL) {
         Status = ShellSetEnvironmentVariable(Command, L"", TRUE);
         if (EFI_ERROR(Status)) {
             return Status;
         }
     }
     if (Enabled) {
         Print(L"ERROR: %s is enabled but no SCT sequence file was configured.\n", RunFlag);
         return EFI_INVALID_PARAMETER;
     }
     return EFI_SUCCESS;
 }

 CHAR16 *GenerateSctCommandString(SCT_CONFIG *SctConfig){
     CHAR16 *CommandString = NULL;
     UINTN CommandStringLength = 0;

     /* Always generate sct command when -sct flag is passed */
     if (1)
     { 
         if (SctConfig->SctUiMode)
         {
             CommandStringLength = StrLen(L"sct -u") + 1;
             CommandString = AllocatePool(CommandStringLength * sizeof(CHAR16));
             StrCpyS(CommandString, CommandStringLength, L"sct -u");
         }
         else
         {
             CommandStringLength = StrLen(L"sct -s ") + StrLen(SctConfig->SequenceFile) + 1;
             CommandString = AllocatePool(CommandStringLength * sizeof(CHAR16));
             StrCpyS(CommandString, CommandStringLength, L"sct -s ");
             StrCatS(CommandString, CommandStringLength, SctConfig->SequenceFile);
         }
     }

     return CommandString;
 }
 
 INTN EFIAPI run_sct_logic(UINTN Argc, IN CHAR16 **Argv){
     EFI_STATUS Status;
     EFI_FILE_HANDLE Root = NULL, File = NULL;
     EFI_HANDLE *Handles = NULL;
     CHAR8 *Content = NULL;
     UINTN ContentSize = 0;
     CHAR16 *ConfigFileContent = NULL;
     CHAR16 *SetShellVariable = NULL;
 
    // Locate and open the config file
    Status = LocateConfigFile(&Root, &File);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to locate config file: %r\n", Status);
        return Status;
    }
 
     // Read the file content
     Status = ReadFileContent(File, &Content, &ContentSize);
     if (EFI_ERROR(Status))
     {
         Print(L"Error reading file content: %r\n", Status);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         FreePool(Content);
         return Status;
     }
 
     // Convert ASCII content to Unicode
     ConfigFileContent = AllocateZeroPool((AsciiStrLen(Content) + 1) * sizeof(CHAR16));
     AsciiStrToUnicodeStrS(Content, ConfigFileContent, AsciiStrLen(Content) + 1);
 
     // Parse SCT configuration
     SCT_CONFIG *SctConfig = ParseSctConfig(ConfigFileContent);
     if (SctConfig == NULL)
     {
         Print(L"Failed to parse SCT configuration\n");
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return EFI_OUT_OF_RESOURCES;
     }
 
     if (!SctConfig->SctUiMode &&
         (SctConfig->SequenceFile == NULL || ConfigTextEquals(SctConfig->SequenceFile, L""))) {
         Status = NoSctSequence(SctConfig->Enabled, L"automation_sct_run", L"SctCommand");
         goto SctCleanup;
     }

     // Generate SCT command string
     CHAR16 *SctCommandString = GenerateSctCommandString(SctConfig);
     if (SctCommandString == NULL)
     {
         Print(L"Failed to generate SCT command string\n");
         if (SctConfig->SequenceFile != NULL) {
             FreePool(SctConfig->SequenceFile);
         }
         FreePool(SctConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return EFI_OUT_OF_RESOURCES;
     }
 
     // Print the generated SCT command string
     Print(L"SCT Command String: %s\n", SctCommandString);
 
     // Set SctEnableDisable environment variable
     if (SctConfig->Enabled)
     {
        SetShellVariable = L"true";
    }
    else
    {
       SetShellVariable = L"false";
    }
    Status = ShellSetEnvironmentVariable(L"automation_sct_run", SetShellVariable, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(SctConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         return (INTN)Status;
     }
    // Set the command string as an environment variable
     Status = ShellSetEnvironmentVariable(L"SctCommand", SctCommandString, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(SctConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         return (INTN)Status;
     }
 SctCleanup:
     if (SctConfig->SequenceFile != NULL) {
         FreePool(SctConfig->SequenceFile);
     }
     FreePool(SctConfig);
     FreePool(ConfigFileContent);
     FreePool(Content);
     File->Close(File);
     Root->Close(Root);
     return Status;
 }
 
 static CHAR8 *TrimRunValue(CHAR8 *Text)
 {
     CHAR8 *End;
     while (*Text == ' ' || *Text == '\t') {
         ++Text;
     }
     End = Text + AsciiStrLen(Text);
     while (End > Text && (End[-1] == ' ' || End[-1] == '\t' || End[-1] == '\r')) {
         *--End = '\0';
     }
     return Text;
 }

 static EFI_STATUS SetRunProfile(CHAR8 *Content)
 {
     BOOLEAN Custom = FALSE, Server = FALSE, Virtual = FALSE, Vbsa = FALSE;
     BOOLEAN NewProfile = FALSE;
     CONST CHAR8 *InvalidPresetFlag = NULL;
     CONST CHAR8 *InvalidSuiteFlag = NULL, *AutomationValue = NULL, *CustomAlias = NULL;
     CONST CHAR8 *CustomRunValue = NULL;
     static CONST struct { CONST CHAR8 *Section; CONST CHAR8 *Key; CONST CHAR8 *Name; } SuiteFlags[] = {
         {"[BSA]", "automation_bsa_run", "BSA"}, {"[VBSA]", "automation_vbsa_run", "VBSA"},
         {"[SBSA]", "automation_sbsa_run", "SBSA"}, {"[SCT]", "automation_sct_run", "SCT"},
         {"[SCRT]", "automation_scrt_run", "SCRT"}, {"[FWTS]", "automation_fwts_run", "FWTS"},
         {"[SBMR]", "automation_sbmr_in_band_run", "SBMR-IB"}, {"[SBMR]", "automation_sbmr_out_of_band_run", "SBMR-OOB"},
         {"[BBSR_SCT]", "automation_bbsr_sct_run", "BBSR-SCT"}, {"[BBSR_FWTS]", "automation_bbsr_fwts_run", "BBSR-FWTS"},
         {"[BBSR_TPM]", "automation_bbsr_tpm_run", "BBSR-TPM"}
     };
     BOOLEAN Selected[ARRAY_SIZE(SuiteFlags)] = { FALSE };
     CHAR8 *Section = "", *Next, *Key, *Value;
     EFI_STATUS Status;

     while (Content != NULL) {
         Next = AsciiStrStr(Content, "\n");
         if (Next != NULL) {
             *Next++ = '\0';
         }
         Key = TrimRunValue(Content);
         Content = Next;
         if (*Key == '[') {
             Section = Key;
             continue;
         }
         Value = AsciiStrStr(Key, "=");
         if (Value == NULL) {
             continue;
         }
         *Value++ = '\0';
         Key = TrimRunValue(Key);
         Value = TrimRunValue(Value);

         BOOLEAN *Flag = NULL;
         if (AsciiStrCmp(Section, "[AUTOMATION]") == 0) {
             if (AsciiStriCmp(Key, "custom_run") == 0) {
                 CustomRunValue = Value;
                 NewProfile = TRUE;
             } else if (AsciiStriCmp(Key, "config_enabled_for_custom_run") == 0) {
                 CustomAlias = Value;
                 NewProfile = TRUE;
             } else if (AsciiStriCmp(Key, "config_enabled_for_automation_run") == 0) {
                 AutomationValue = Value;
             } else if (AsciiStriCmp(Key, "server_run") == 0) {
                 Flag = &Server;
                 NewProfile = TRUE;
             } else if (AsciiStriCmp(Key, "virtual_run") == 0) {
                 Flag = &Virtual;
                 NewProfile = TRUE;
             }
         } else {
             // Custom execution must reject malformed suite switches before starting SCT.
             for (UINTN Index = 0; Index < ARRAY_SIZE(SuiteFlags); ++Index) {
                 if (AsciiStrCmp(Section, SuiteFlags[Index].Section) != 0 ||
                     AsciiStriCmp(Key, SuiteFlags[Index].Key) != 0) {
                     continue;
                 }
                 BOOLEAN Enabled = (AsciiStriCmp(Value, "true") == 0);
                 Selected[Index] = Enabled;
                 if (!Enabled && AsciiStriCmp(Value, "false") != 0) {
                     InvalidSuiteFlag = Key;
                 }
                 if (AsciiStrCmp(Section, "[VBSA]") == 0) {
                     Vbsa = Enabled;
                 }
                 break;
             }
         }
         if (Flag != NULL) {
             if (AsciiStriCmp(Value, "true") == 0) {
                 *Flag = TRUE;
             } else if (AsciiStriCmp(Value, "false") == 0) {
                 *Flag = FALSE;
             } else if (InvalidPresetFlag == NULL) {
                 // The Custom switch may appear later in the INI.
                 InvalidPresetFlag = Key;
             }
         }
     }

     // Archived INIs keep their previous precedence; custom_run overrides both spellings.
     CONST CHAR8 *CustomValue = AutomationValue != NULL ? AutomationValue : CustomAlias;
     if (CustomRunValue != NULL) {
         CustomValue = CustomRunValue;
     }
     if (CustomValue != NULL) {
         Custom = (AsciiStriCmp(CustomValue, "true") == 0);
         if (NewProfile && !Custom && AsciiStriCmp(CustomValue, "false") != 0) {
             Print(L"ERROR: %a must be true or false\n", CustomRunValue != NULL ? "custom_run" : AutomationValue != NULL ?
                   "config_enabled_for_automation_run" : "config_enabled_for_custom_run");
             return EFI_INVALID_PARAMETER;
         }
     }
     CONST CHAR8 *InvalidFlag = Custom ? InvalidSuiteFlag : InvalidPresetFlag;
     if (NewProfile && InvalidFlag != NULL) {
         Print(L"ERROR: %a must be true or false\n", InvalidFlag);
         return EFI_INVALID_PARAMETER;
     }
     if (!Custom && Server && Virtual) {
         Print(L"ERROR: server_run and virtual_run cannot both select a preset\n");
         return EFI_INVALID_PARAMETER;
     }

     // Suite launchers use their default command for presets and the INI for custom runs.
     Status = ShellSetEnvironmentVariable(L"config_enabled_for_automation_run", Custom ? L"true" : L"false", TRUE);
     if (!EFI_ERROR(Status)) {
         Status = ShellSetEnvironmentVariable(L"server_run", Server ? L"true" : L"false", TRUE);
     }
     if (!EFI_ERROR(Status)) {
         Status = ShellSetEnvironmentVariable(L"run_vbsa", (Custom ? Vbsa : Virtual) ? L"true" : L"false", TRUE);
     }
     if (!EFI_ERROR(Status) && NewProfile) {
         Print(L"ACS run selection: %s run\n",
               Custom ? L"Custom" : Server ? L"Server" : Virtual ? L"Virtual" : L"Default");
         if (Custom) {
             Print(L"INFO: server_run and virtual_run are ignored for suite selection.\n");
             BOOLEAN Any = FALSE;
             Print(L"INFO: Selected suites:");
             for (UINTN Index = 0; Index < ARRAY_SIZE(SuiteFlags); ++Index) {
                 if (Selected[Index]) {
                     Print(L" %a", SuiteFlags[Index].Name);
                     Any = TRUE;
                 }
             }
             Print(Any ? L"\n" : L" none\n");
         } else {
             Print(L"INFO: Selected suites: %s\n", Server ?
                   L"BSA SBSA SCT SCRT FWTS SBMR-IB SBMR-OOB BBSR-SCT BBSR-FWTS BBSR-TPM" :
                   Virtual ? L"VBSA SCT SCRT FWTS" : L"BSA SCT SCRT FWTS");
         }
     }
     return Status;
 }

 static EFI_STATUS ReadRunProfile(SHELL_FILE_HANDLE File)
 {
     UINT64 FileSize;
     UINTN Size;
     CHAR8 *Content;
     EFI_STATUS Status = ShellGetFileSize(File, &FileSize);
     if (EFI_ERROR(Status)) {
         return Status;
     }
     if (FileSize >= MAX_UINTN) {
         return EFI_BAD_BUFFER_SIZE;
     }
     Size = (UINTN)FileSize;
     Content = AllocateZeroPool(Size + 1);
     if (Content == NULL) {
         return EFI_OUT_OF_RESOURCES;
     }
     Status = ShellReadFile(File, &Size, Content);
     if (!EFI_ERROR(Status)) {
         Status = SetRunProfile(Content);
     }
     FreePool(Content);
     return Status;
 }
 
 SCRT_CONFIG *ParseScrtConfig(CHAR16 *ConfigFileContent){
     SCRT_CONFIG *ScrtConfig = NULL;
     CHAR16 *Line = ConfigFileContent;
     BOOLEAN scrtSection = FALSE;
 
     // Allocate memory for SCT config
     ScrtConfig = AllocateZeroPool(sizeof(SCRT_CONFIG));
     if (ScrtConfig == NULL)
     {
         Print(L"Error: Unable to allocate memory for SCT config\n");
         return NULL;
     }
 
     // Initialize SCT config
     ScrtConfig->Enabled = FALSE;
 
     // Split config file content into lines
     while (*Line != L'\0')
     {
         // Find the end of the current line
         CHAR16 *EndOfLine = Line;
         while (*EndOfLine != L'\n' && *EndOfLine != L'\0')
         {
             EndOfLine++;
         }
 
         // Create a temporary string for the current line
         UINTN LineLength = (UINTN)(EndOfLine - Line);
         CHAR16 *TempLine = AllocatePool((LineLength + 1) * sizeof(CHAR16));
         if (TempLine == NULL)
         {
             Print(L"Error: Unable to allocate memory for temporary line\n");
             return NULL;
         }
         StrnCpyS(TempLine, (LineLength + 1), Line, LineLength);
         TempLine[LineLength] = L'\0'; // Ensure null-termination
 
         // Check if line starts with [SCRT]
         if (StrnCmp(TempLine, L"[AUTOMATION]", 5) == 0)
         {
             scrtSection = TRUE;
         }
 
         if (scrtSection)
         {
             // Remove leading and trailing whitespaces
             CHAR16 *StartOfLine = TempLine;
             while ((*StartOfLine == L' ') || (*StartOfLine == L'\t'))
             {
                 StartOfLine++;
             }
             CHAR16 *EndOfTempLine = StartOfLine;
             while (*EndOfTempLine != L'\0')
             {
                 EndOfTempLine++;
             }
             EndOfTempLine--;
             while ((EndOfTempLine > StartOfLine) && ((*EndOfTempLine == L' ') || (*EndOfTempLine == L'\t')))
             {
                 *EndOfTempLine = L'\0';
                 EndOfTempLine--;
             }
 
             // SbsaSkip empty lines
             if (*StartOfLine == L'\0')
             {
                 FreePool(TempLine);
                 if (*EndOfLine != L'\0')
                 {
                     Line = EndOfLine + 1;
                 }
                 else
                 {
                     Print(L"Error: Unexpected end of file...\n");
                     break;
                 }
                 continue;
             }
 
             // Split line into key-value pair
             CHAR16 *EqualSign = StartOfLine;
             while (*EqualSign != L'=' && *EqualSign != L'\0')
             {
                 EqualSign++;
             }
 
             if (*EqualSign == L'=')
             {
                 CHAR16 *Key = StartOfLine;
                 *EqualSign = L'\0'; // Null-terminate the Key string
                 CHAR16 *Value = EqualSign + 1;
 
                 // Remove leading and trailing whitespaces from key and value
                 CHAR16 *EndOfKey = Key;
                 while (*EndOfKey != L'\0')
                 {
                     EndOfKey++;
                 }
                 EndOfKey--;
                 while ((EndOfKey > Key) && ((*EndOfKey == L' ') || (*EndOfKey == L'\t')))
                 {
                     *EndOfKey = L'\0';
                     EndOfKey--;
                 }
 
                 CHAR16 *EndOfValue = Value;
                 while (*EndOfValue != L'\0')
                 {
                     EndOfValue++;
                 }
                 EndOfValue--; // Point to the last character of the string
 
                 while ((*Value == L' ') || (*Value == L'\t'))
                 {
                     Value++;
                 }
 
                 while ((EndOfValue > Value) && ((*EndOfValue == L' ') || (*EndOfValue == L'\t')))
                 {
                     *EndOfValue = L'\0';
                     EndOfValue--;
                 }
 
                 // Handle key-value pairs
                 if (Value != NULL && *Value != L'\0')
                 {
                     if (ConfigTextEquals(Key, L"automation_scrt_run"))
                     {
                         if (ConfigTextEquals(Value, L"true"))
                         {
                             ScrtConfig->Enabled = TRUE;
                         }
                         else
                         {
                             ScrtConfig->Enabled = FALSE;
                         }
                     }
                 }
             }
         }
        FreePool(TempLine);
 
         // Move to the next line
         if (*EndOfLine != L'\0')
         {
             Line = EndOfLine + 1;
         }
         else
         {
             Print(L"Error: Unexpected end of file...\n");
             break;
         }
     }
     return ScrtConfig;
 }
 
 INTN EFIAPI run_scrt_logic(UINTN Argc, IN CHAR16 **Argv){
     EFI_STATUS Status;
     EFI_FILE_HANDLE Root = NULL, File = NULL;
     EFI_HANDLE *Handles = NULL;
     CHAR8 *Content = NULL;
     UINTN ContentSize = 0;
     CHAR16 *ConfigFileContent = NULL;
     CHAR16 *SetShellVariable = NULL;
 
    // Locate and open the config file
    Status = LocateConfigFile(&Root, &File);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to locate config file: %r\n", Status);
        return Status;
    }
 
     // Read the file content
     Status = ReadFileContent(File, &Content, &ContentSize);
     if (EFI_ERROR(Status))
     {
         Print(L"Error reading file content: %r\n", Status);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         FreePool(Content);
         return Status;
     }
 
     // Convert ASCII content to Unicode
     ConfigFileContent = AllocateZeroPool((AsciiStrLen(Content) + 1) * sizeof(CHAR16));
     AsciiStrToUnicodeStrS(Content, ConfigFileContent, AsciiStrLen(Content) + 1);
 
     // Parse SCT configuration
     SCRT_CONFIG *ScrtConfig = ParseScrtConfig(ConfigFileContent);
     if (ScrtConfig == NULL)
     {
         Print(L"Failed to parse SCT configuration\n");
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return EFI_OUT_OF_RESOURCES;
     }
 
     // Set SctEnableDisable environment variable
     if (ScrtConfig->Enabled)
     {
        SetShellVariable = L"true";
     }
     else
     {
        SetShellVariable = L"false";
     }
     Status = ShellSetEnvironmentVariable(L"automation_scrt_run",SetShellVariable, TRUE);
     if (EFI_ERROR(Status))
     {
         Print(L"Failed to set environment variable: %r\n", Status);
         FreePool(ScrtConfig);
         FreePool(ConfigFileContent);
         FreePool(Content);
         File->Close(File);
         Root->Close(Root);
         FreePool(Handles);
         return (INTN)Status;
     }
     FreePool(ScrtConfig);
     FreePool(ConfigFileContent);
     FreePool(Content);
     File->Close(File);
     Root->Close(Root);
     FreePool(Handles);
 
     return EFI_SUCCESS;
 }


 BBSR_SCT_CONFIG *ParseBbsrSctConfig(CHAR16 *ConfigFileContent){
    BBSR_SCT_CONFIG *BbsrSctConfig = NULL;
    CHAR16 *Line = ConfigFileContent;
    BOOLEAN bbsrsctSection = FALSE;

    // Allocate memory for BBSR_SCT config
    BbsrSctConfig = AllocateZeroPool(sizeof(BBSR_SCT_CONFIG));
    if (BbsrSctConfig == NULL)
    {
        Print(L"Error: Unable to allocate memory for BBSR_SCT config\n");
        return NULL;
    }

    // Initialize BBSR_SCT config
    BbsrSctConfig->BbsrSctEnabled = FALSE;
    BbsrSctConfig->SequenceFile = NULL;

    // Split config file content into lines
    while (*Line != L'\0')
    {
        // Find the end of the current line
        CHAR16 *EndOfLine = Line;
        while (*EndOfLine != L'\n' && *EndOfLine != L'\0')
        {
            EndOfLine++;
        }

        // Create a temporary string for the current line
        UINTN LineLength = (UINTN)(EndOfLine - Line);
        CHAR16 *TempLine = AllocatePool((LineLength + 1) * sizeof(CHAR16));
        if (TempLine == NULL)
        {
            Print(L"Error: Unable to allocate memory for temporary line\n");
            return NULL;
        }
        StrnCpyS(TempLine, (LineLength + 1), Line, LineLength);
        TempLine[LineLength] = L'\0'; // Ensure null-termination

        // Check if line starts with [BBSR_SCT]
        if (StrnCmp(TempLine, L"[BBSR_SCT]", 5) == 0)
        {
            bbsrsctSection = TRUE;
        }

        if (bbsrsctSection)
        {
            // Remove leading and trailing whitespaces
            CHAR16 *StartOfLine = TempLine;
            while ((*StartOfLine == L' ') || (*StartOfLine == L'\t'))
            {
                StartOfLine++;
            }
            CHAR16 *EndOfTempLine = StartOfLine;
            while (*EndOfTempLine != L'\0')
            {
                EndOfTempLine++;
            }
            EndOfTempLine--;
            while ((EndOfTempLine > StartOfLine) && ((*EndOfTempLine == L' ') || (*EndOfTempLine == L'\t')))
            {
                *EndOfTempLine = L'\0';
                EndOfTempLine--;
            }

            // SbsaSkip empty lines
            if (*StartOfLine == L'\0')
            {
                FreePool(TempLine);
                if (*EndOfLine != L'\0')
                {
                    Line = EndOfLine + 1;
                }
                else
                {
                    Print(L"Error: Unexpected end of file...\n");
                    break;
                }
                continue;
            }

            // Split line into key-value pair
            CHAR16 *EqualSign = StartOfLine;
            while (*EqualSign != L'=' && *EqualSign != L'\0')
            {
                EqualSign++;
            }

            if (*EqualSign == L'=')
            {
                CHAR16 *Key = StartOfLine;
                *EqualSign = L'\0'; // Null-terminate the Key string
                CHAR16 *Value = EqualSign + 1;

                // Remove leading and trailing whitespaces from key and value
                CHAR16 *EndOfKey = Key;
                while (*EndOfKey != L'\0')
                {
                    EndOfKey++;
                }
                EndOfKey--;
                while ((EndOfKey > Key) && ((*EndOfKey == L' ') || (*EndOfKey == L'\t')))
                {
                    *EndOfKey = L'\0';
                    EndOfKey--;
                }

                CHAR16 *EndOfValue = Value;
                while (*EndOfValue != L'\0')
                {
                    EndOfValue++;
                }
                EndOfValue--; // Point to the last character of the string

                while ((*Value == L' ') || (*Value == L'\t'))
                {
                    Value++;
                }

                while ((EndOfValue > Value) && ((*EndOfValue == L' ') || (*EndOfValue == L'\t')))
                {
                    *EndOfValue = L'\0';
                    EndOfValue--;
                }

                // Handle key-value pairs
                if (Value != NULL && *Value != L'\0')
                {
                    if (ConfigTextEquals(Key, L"automation_bbsr_sct_run"))
                    {
                        if (ConfigTextEquals(Value, L"true"))
                        {
                            BbsrSctConfig->BbsrSctEnabled = TRUE;
                        }
                        else
                        {
                            BbsrSctConfig->BbsrSctEnabled = FALSE;
                        }
                    }
                    else if (StrnCmp(Key, L"bbsr_sct_sequence_file", 22) == 0)
                    {
                        BbsrSctConfig->SequenceFile = AllocatePool((StrLen(Value) + 1) * sizeof(CHAR16));
                        if (BbsrSctConfig->SequenceFile != NULL)
                        {
                            StrCpyS(BbsrSctConfig->SequenceFile, (StrLen(Value) + 1), Value);
                        }
                    }
                }
            }
        }
        FreePool(TempLine);

        // Move to the next line
        if (*EndOfLine != L'\0')
        {
            Line = EndOfLine + 1;
        }
        else
        {
            Print(L"Error: Unexpected end of file...\n");
            break;
        }
    }
    return BbsrSctConfig;
}

CHAR16 *GenerateBbsrSctCommandString(BBSR_SCT_CONFIG *BbsrSctConfig){
    CHAR16 *CommandString = NULL;
    UINTN CommandStringLength = 0;

    CommandStringLength = StrLen(L"sct -s ") + StrLen(BbsrSctConfig->SequenceFile) + 1;
    CommandString = AllocatePool(CommandStringLength * sizeof(CHAR16));
    StrCpyS(CommandString, CommandStringLength, L"sct -s ");
    StrCatS(CommandString, CommandStringLength, BbsrSctConfig->SequenceFile);

    return CommandString;
}

INTN EFIAPI run_bbsr_sct_logic(UINTN Argc, IN CHAR16 **Argv){
    EFI_STATUS Status;
    EFI_FILE_HANDLE Root = NULL, File = NULL;
    EFI_HANDLE *Handles = NULL;
    CHAR8 *Content = NULL;
    UINTN ContentSize = 0;
    CHAR16 *ConfigFileContent = NULL;
    CHAR16* SetShellVariable = NULL ;

   // Locate and open the config file
   Status = LocateConfigFile(&Root, &File);
   if (EFI_ERROR(Status))
   {
       Print(L"Failed to locate config file: %r\n", Status);
       return Status;
   }

    // Read the file content
    Status = ReadFileContent(File, &Content, &ContentSize);
    if (EFI_ERROR(Status))
    {
        Print(L"Error reading file content: %r\n", Status);
        File->Close(File);
        Root->Close(Root);
        FreePool(Handles);
        FreePool(Content);
        return Status;
    }

    // Convert ASCII content to Unicode
    ConfigFileContent = AllocateZeroPool((AsciiStrLen(Content) + 1) * sizeof(CHAR16));
    AsciiStrToUnicodeStrS(Content, ConfigFileContent, AsciiStrLen(Content) + 1);

    // Parse BBSR_SCT configuration
    BBSR_SCT_CONFIG *BbsrSctConfig = ParseBbsrSctConfig(ConfigFileContent);
    if (BbsrSctConfig == NULL)
    {
        Print(L"Failed to parse BBSR_SCT configuration\n");
        FreePool(ConfigFileContent);
        FreePool(Content);
        File->Close(File);
        Root->Close(Root);
        FreePool(Handles);
        return EFI_OUT_OF_RESOURCES;
    }

    if (BbsrSctConfig->SequenceFile == NULL || ConfigTextEquals(BbsrSctConfig->SequenceFile, L"")) {
        Status = NoSctSequence(BbsrSctConfig->BbsrSctEnabled, L"automation_bbsr_sct_run", L"BbsrSctCommand");
        goto BbsrSctCleanup;
    }

    // Generate BBSR_SCT command string
    CHAR16 *BbsrSctCommandString = GenerateBbsrSctCommandString(BbsrSctConfig);
    if (BbsrSctCommandString == NULL)
    {
        Print(L"Failed to generate BBSR_SCT command string\n");
        FreePool(BbsrSctConfig->SequenceFile);
        FreePool(BbsrSctConfig);
        FreePool(ConfigFileContent);
        FreePool(Content);
        File->Close(File);
        Root->Close(Root);
        FreePool(Handles);
        return EFI_OUT_OF_RESOURCES;
    }

    // Print the generated BBSR_SCT command string
    Print(L"BBSR_SCT Command String: %s\n", BbsrSctCommandString);

    // Set BbsrSctEnableDisable environment variable
    if (BbsrSctConfig->BbsrSctEnabled)
    {
        SetShellVariable = L"true";
    }
    else
    {
        SetShellVariable = L"false";
    }
    Status = ShellSetEnvironmentVariable(L"automation_bbsr_sct_run",SetShellVariable, TRUE);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to set environment variable: %r\n", Status);
        FreePool(BbsrSctConfig);
        FreePool(ConfigFileContent);
        FreePool(Content);
        File->Close(File);
        Root->Close(Root);
        FreePool(Handles);
        return (INTN)Status;
    }
   // Set the command string as an environment variable
    Status = ShellSetEnvironmentVariable(L"BbsrSctCommand", BbsrSctCommandString, TRUE);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to set environment variable: %r\n", Status);
        FreePool(BbsrSctConfig);
        FreePool(ConfigFileContent);
        FreePool(Content);
        File->Close(File);
        Root->Close(Root);
        FreePool(Handles);
        return (INTN)Status;
    }
    
 BbsrSctCleanup:
    if (BbsrSctConfig->SequenceFile != NULL) {
        FreePool(BbsrSctConfig->SequenceFile);
    }
    FreePool(BbsrSctConfig);
    FreePool(ConfigFileContent);
    FreePool(Content);
    File->Close(File);
    Root->Close(Root);
    return Status;
}

 EFI_STATUS LocateConfigFile(EFI_FILE_HANDLE *Root, EFI_FILE_HANDLE *File)
 {
     EFI_STATUS Status;
     UINTN HandleCount;
     EFI_HANDLE *Handles;
     EFI_SIMPLE_FILE_SYSTEM_PROTOCOL *Volume;
     EFI_FILE_HANDLE RootDir;
     UINTN i;
 
     // Locate all file system handles
     Status = gBS->LocateHandleBuffer(ByProtocol, &gEfiSimpleFileSystemProtocolGuid, NULL, &HandleCount, &Handles);
     if (EFI_ERROR(Status) || HandleCount == 0)
     {
         Print(L"Error locating file system handles: %r\n", Status);
         return Status;
     }
 
     // Iterate through all partitions
     for (i = 0; i < HandleCount; i++)
     {
         Status = gBS->HandleProtocol(Handles[i], &gEfiSimpleFileSystemProtocolGuid, (VOID **)&Volume);
         if (EFI_ERROR(Status))
         {
             Print(L"Error handling file system protocol on partition %d: %r\n", i, Status);
             continue;
         }
 
         // Open the volume
         Status = Volume->OpenVolume(Volume, &RootDir);
         if (EFI_ERROR(Status))
         {
             Print(L"Error opening volume on partition %d: %r\n", i, Status);
             continue;
         }
 
         // Try opening the configuration file
         Status = RootDir->Open(RootDir, File, CONFIG_FILE_NAME, EFI_FILE_MODE_READ | EFI_FILE_MODE_WRITE, 0);
         if (!EFI_ERROR(Status))
         {
             *Root = RootDir; // Save the correct partition root
             FreePool(Handles);
             return EFI_SUCCESS;
         }
         else
         {
             RootDir->Close(RootDir);
         }
     }
 
     // If we reach here, config file was not found on any partition
     Print(L"Config file not found on any partition.\n");
     FreePool(Handles);
     return EFI_NOT_FOUND;
 }
 
// DT uses a separate file. The first five entries are the section switches.
#define DT_CONFIG_FILE_NAME L"\\acs_tests\\config\\acs_run_config_dt.ini"

enum {
    DtCustom, DtSct, DtBsa, DtPfdi, DtPost, DtSequence,
    DtModules, DtLevel, DtSelect, DtSkip, DtVerbose, DtCount
};

static CONST struct {
    CONST CHAR8 *Section;
    CONST CHAR8 *Key;
} DtOptions[DtCount] = {
    { "[AUTOMATION]", "custom_run" },
    { "[SCT]", "automation_sct_run" },
    { "[BSA]", "automation_bsa_run" },
    { "[PFDI]", "automation_pfdi_run" },
    { "[POST_SCRIPTS]", "automation_post_scripts_run" },
    { "[SCT]", "sct_sequence_file" },
    { "[BSA]", "bsa_modules" },
    { "[BSA]", "bsa_level" },
    { "[BSA]", "bsa_select_rules" },
    { "[BSA]", "bsa_skip_rules" },
    { "[BSA]", "bsa_verbose" }
};

// The shell editor can save ASCII or UTF-16LE. Decode in place for both
// viewing and parsing, reopening the file each time after an edit.
static EFI_STATUS ReadDtIni(CHAR8 **Text)
{
    SHELL_FILE_HANDLE File;
    UINT64 FileSize;
    UINTN Size, Offset = 0, Step = 1, Length = 0;
    UINT8 *Data;
    EFI_STATUS Status = ShellOpenFileByName(DT_CONFIG_FILE_NAME, &File, EFI_FILE_MODE_READ, 0);
    if (EFI_ERROR(Status)) {
        return Status;
    }
    Status = ShellGetFileSize(File, &FileSize);
    if (EFI_ERROR(Status) || FileSize > SIZE_64KB) {
        ShellCloseFile(&File);
        return EFI_ERROR(Status) ? Status : EFI_BAD_BUFFER_SIZE;
    }
    Size = (UINTN)FileSize;
    Data = AllocatePool(Size + 1);
    if (Data == NULL) {
        ShellCloseFile(&File);
        return EFI_OUT_OF_RESOURCES;
    }
    Status = ShellReadFile(File, &Size, Data);
    ShellCloseFile(&File);
    if (EFI_ERROR(Status) || Size != FileSize) {
        FreePool(Data);
        return EFI_DEVICE_ERROR;
    }

    if (Size >= 2 && Data[0] == 0xff && Data[1] == 0xfe) {
        Offset = 2;
        Step = 2;
    } else if (Size >= 3 && Data[0] == 0xef && Data[1] == 0xbb && Data[2] == 0xbf) {
        Offset = 3;
    }
    for (; Offset < Size; Offset += Step) {
        UINT8 Ch = Data[Offset];
        if ((Step == 2 && (Offset + 1 >= Size || Data[Offset + 1] != 0)) ||
            (Ch == '\r' && (Offset + Step >= Size || Data[Offset + Step] != '\n')) ||
            (Ch < ' ' && Ch != '\r' && Ch != '\n' && Ch != '\t') || Ch > '~') {
            FreePool(Data);
            return EFI_UNSUPPORTED;
        }
        if (Ch != '\r') {
            Data[Length++] = Ch;
        }
    }
    Data[Length] = 0;
    *Text = (CHAR8 *)Data;
    return EFI_SUCCESS;
}

static CHAR8 *NextConfigLine(CHAR8 **Text)
{
    CHAR8 *Line = *Text;
    CHAR8 *End = AsciiStrStr(Line, "\n");
    if (End != NULL) {
        *End++ = 0;
    }
    *Text = End;
    return Line;
}

static BOOLEAN ParseDtIni(CHAR8 *Text, CHAR8 **Values, BOOLEAN *Enabled)
{
    CONST CHAR8 *Section = "";
    UINTN Seen = 0;
    BOOLEAN Legacy = FALSE;

    while (Text != NULL) {
        CHAR8 *Line = TrimRunValue(NextConfigLine(&Text));
        UINTN Index;

        if (*Line == 0 || *Line == '#' || *Line == ';') {
            continue;
        }
        if (*Line == '[') {
            for (Index = DtCustom; Index <= DtPost; ++Index) {
                if (AsciiStrCmp(Line, DtOptions[Index].Section) == 0) {
                    break;
                }
            }
            if (Index > DtPost || (Seen & (1U << Index))) {
                return FALSE;
            }
            Seen |= 1U << Index;
            Section = Line;
            continue;
        }

        CHAR8 *Value = AsciiStrStr(Line, "=");
        if (Value == NULL) {
            return FALSE;
        }
        *Value++ = 0;
        CHAR8 *Key = TrimRunValue(Line);
        if (AsciiStriCmp(Key, "custom_run_flag") == 0) {
            Key = "custom_run";
            Legacy = TRUE;
        }
        for (Index = 0; Index < DtCount; ++Index) {
            if (AsciiStriCmp(Key, DtOptions[Index].Key) == 0 &&
                AsciiStrCmp(Section, DtOptions[Index].Section) == 0) {
                break;
            }
        }
        if (Index == DtCount || Values[Index] != NULL) {
            Print(L"Unknown or duplicate DT setting: %a %a\n", Section, Key);
            return FALSE;
        }
        Values[Index] = TrimRunValue(Value);
    }

    for (UINTN Index = DtCustom; Index <= DtPost; ++Index) {
        CONST CHAR8 *Value = Values[Index];
        if (Value == NULL && Index != DtCustom) {
            continue;
        }
        if (Value != NULL && AsciiStriCmp(Value, Legacy ? "1" : "true") == 0) {
            Enabled[Index] = TRUE;
        } else if (Value == NULL || AsciiStriCmp(Value, Legacy ? "0" : "false") != 0) {
            Print(L"Invalid or missing %a. Expected %a.\n", DtOptions[Index].Key,
                  Legacy ? "0 or 1" : "true or false");
            return FALSE;
        }
    }
    return TRUE;
}

static BOOLEAN ValidBsaList(CHAR8 *Value, BOOLEAN Modules)
{
    static CONST CHAR8 *CONST Names[] = {
        "PE", "GIC", "SMMU", "MEM_MAP", "PERIPHERAL", "TIMER", "WATCHDOG", "PCIE",
        "POWER_WAKEUP", "PMU", "RAS", "NIST", "MPAM", "ETE", "TPM"
    };

    if (AsciiStrLen(Value) > 255) {
        return FALSE;
    }
    while (TRUE) {
        CHAR8 *End = AsciiStrStr(Value, ",");
        UINTN Length = End == NULL ? AsciiStrLen(Value) : (UINTN)(End - Value);
        if (Modules) {
            UINTN Index;
            for (Index = 0; Index < ARRAY_SIZE(Names); ++Index) {
                if (AsciiStrLen(Names[Index]) == Length &&
                    AsciiStrnCmp(Value, Names[Index], Length) == 0) {
                    break;
                }
            }
            if (Index == ARRAY_SIZE(Names)) {
                return FALSE;
            }
        } else {
            if (Length < 3 || AsciiStrnCmp(Value, "B_", 2) != 0) {
                return FALSE;
            }
            for (UINTN Index = 2; Index < Length; ++Index) {
                CHAR8 Ch = Value[Index];
                if (!(Ch >= 'a' && Ch <= 'z') && !(Ch >= 'A' && Ch <= 'Z') &&
                    !(Ch >= '0' && Ch <= '9') && Ch != '_') {
                    return FALSE;
                }
            }
        }
        if (End == NULL) {
            return TRUE;
        }
        Value = End + 1;
    }
}

static BOOLEAN ValidBsaOption(UINTN Index, CHAR8 *Value)
{
    if (Index == DtLevel) {
        return AsciiStrCmp(Value, "1") == 0;
    }
    if (Index == DtVerbose) {
        return Value[0] >= '1' && Value[0] <= '5' && Value[1] == 0;
    }
    return ValidBsaList(Value, Index == DtModules);
}

static INTN RunDtConfig(VOID)
{
    static CONST CHAR16 *CONST Switches[] = { L"dt_sct", L"dt_bsa", L"dt_pfdi" };
    static CONST CHAR16 *CONST Options[] = { L"-m", L"-l", L"-r", L"-skip", L"-v" };
    CHAR8 *Values[DtCount] = { NULL };
    BOOLEAN Enabled[DtPost + 1] = { FALSE };
    CHAR8 *Text = NULL;
    CONST CHAR16 *Sequence = L"EBBR.seq";
    // Three lists of up to 255 characters, plus flags and numeric arguments.
    CHAR16 Args[800] = { 0 };
    UINTN Length = 0;
    EFI_STATUS Status;

    Status = ReadDtIni(&Text);
    if (EFI_ERROR(Status) || !ParseDtIni(Text, Values, Enabled)) {
        Print(L"DT config is unreadable or invalid. Running default configuration.\n");
        Enabled[DtCustom] = FALSE;
    }

    if (Enabled[DtCustom] && Enabled[DtSct] && Values[DtSequence] != NULL) {
        if (AsciiStrCmp(Values[DtSequence], "EBBR_manual.seq") == 0) {
            Sequence = L"EBBR_manual.seq";
        } else if (AsciiStrCmp(Values[DtSequence], "EBBR.seq") != 0) {
            Print(L"Invalid sct_sequence_file. Using EBBR.seq.\n");
        }
    }
    if (Enabled[DtCustom] && Enabled[DtBsa]) {
        for (UINTN Index = DtModules; Index <= DtVerbose; ++Index) {
            CHAR8 *Value = Values[Index];
            if (Value == NULL || *Value == 0) {
                continue;
            }
            if (!ValidBsaOption(Index, Value)) {
                Print(L"Invalid %a. Using the BSA default for this option.\n", DtOptions[Index].Key);
                continue;
            }
            Length += UnicodeSPrint(Args + Length, (ARRAY_SIZE(Args) - Length) * sizeof(CHAR16),
                                    L" %s %a", Options[Index - DtModules], Value);
        }
    }
    if (Text != NULL) {
        FreePool(Text);
    }

    Status = ShellSetEnvironmentVariable(L"dt_sequence", Sequence, TRUE);
    if (!EFI_ERROR(Status)) {
        // The shell deletes a variable when its value is empty.
        Status = ShellSetEnvironmentVariable(L"dt_bsa_args", Length == 0 ? L" " : Args, TRUE);
    }
    for (UINTN Index = 0; Index < ARRAY_SIZE(Switches) && !EFI_ERROR(Status); ++Index) {
        BOOLEAN Run = !Enabled[DtCustom] || Enabled[DtSct + Index];
        Status = ShellSetEnvironmentVariable(Switches[Index], Run ? L"true" : L"false", TRUE);
    }
    return EFI_ERROR(Status) ? 1 : 0;
}

static EFI_STATUS ViewDtConfig(VOID)
{
    CHAR8 *Text, *Line;
    EFI_STATUS Status = ReadDtIni(&Text);
    if (EFI_ERROR(Status)) {
        Print(L"Could not read the DT config: %r\n", Status);
        return Status;
    }
    Line = Text;
    while (Line != NULL) {
        Print(L"%a\n", NextConfigLine(&Line));
    }
    FreePool(Text);
    return EFI_SUCCESS;
}

// Reopen the saved file on every view. Ignore control keys left by the editor.
static INTN DtConfigMenu(VOID)
{
    EFI_INPUT_KEY Key;
    UINTN Index;
    EFI_STATUS Status, CommandStatus;

    while (TRUE) {
        Print(L"\nOptions:\n1. View Config\n2. Update Config\n3. Exit\nEnter your choice: ");
        while (TRUE) {
            Status = gBS->WaitForEvent(1, &gST->ConIn->WaitForKey, &Index);
            if (EFI_ERROR(Status)) {
                return (INTN)Status;
            }
            Status = gST->ConIn->ReadKeyStroke(gST->ConIn, &Key);
            if (Status == EFI_NOT_READY) {
                continue;
            }
            if (EFI_ERROR(Status)) {
                return (INTN)Status;
            }
            if (Key.ScanCode == SCAN_NULL && Key.UnicodeChar >= L'1' && Key.UnicodeChar <= L'3') {
                break;
            }
        }
        if (Key.UnicodeChar == L'3') {
            Print(L"\nExiting Parser APP.\n");
            return 0;
        }
        if (Key.UnicodeChar == L'1') {
            Print(L"\nFull Config File Content:\n\n");
            ViewDtConfig();
            continue;
        }
        Print(L"\nUpdating Config Values:\nF2 saves the file. F3 returns to the menu.\n");
        CommandStatus = EFI_SUCCESS;
        Status = ShellExecute(&gImageHandle, L"edit " DT_CONFIG_FILE_NAME, FALSE, NULL, &CommandStatus);
        if (EFI_ERROR(Status) || CommandStatus != EFI_SUCCESS) {
            Print(L"Config editor failed: %r\n", EFI_ERROR(Status) ? Status : CommandStatus);
        }
    }
}

 INTN EFIAPI ShellAppMain(IN UINTN Argc, IN CHAR16 **Argv)
 {
     EFI_STATUS Status;
     SHELL_FILE_HANDLE FileHandle;

     if (Argc == 2 && StrCmp(Argv[1], L"-dt") == 0) {
         return RunDtConfig();
     }
     if (Argc == 2 && StrCmp(Argv[1], L"-dt-view") == 0) {
         return (INTN)ViewDtConfig();
     }
     if (Argc == 2 && StrCmp(Argv[1], L"-dt-menu") == 0) {
         return DtConfigMenu();
     }

     // Attempt to open the config file
     Status = ShellOpenFileByName(CONFIG_FILE_NAME, &FileHandle, EFI_FILE_MODE_READ, 0);
     if (EFI_ERROR(Status)) {
         Print(L"Error: Config file not found at %s\n", CONFIG_FILE_NAME);
         return Status; // Return error if file is missing
     }
 
     if (Argc == 2 && StrCmp(Argv[1], L"-automation") == 0) {
         Status = ReadRunProfile(FileHandle);
         ShellCloseFile(&FileHandle);
         return Status;
     }

     // Close the file since it exists
     ShellCloseFile(&FileHandle);

     if (Argc == 1)
     {
         EFI_STATUS Status;
         EFI_FILE_HANDLE Root = NULL, File = NULL;
         EFI_HANDLE *Handles = NULL;
         CHAR8 *Content = NULL;
         UINTN ContentSize = 0;
         UINTN Index;
         EFI_INPUT_KEY KeyInput;
 
         // Locate all the handles that support the Simple File System Protocol
    // Locate and open the config file
    Status = LocateConfigFile(&Root, &File);
    if (EFI_ERROR(Status))
    {
        Print(L"Failed to locate config file: %r\n", Status);
        return Status;
    }

 
         // Print(L"\nFull Config File Content:\n\n%a\n", Content);
 
         while (TRUE)
         {
             Print(L"\nOptions:\n");
             Print(L"1. View Config\n");
             Print(L"2. Update Config\n");
             Print(L"3. Exit\n");
             Print(L"Enter your choice: ");
 
             gBS->WaitForEvent(1, &gST->ConIn->WaitForKey, &Index);
             gST->ConIn->ReadKeyStroke(gST->ConIn, &KeyInput);
 
             switch (KeyInput.UnicodeChar)
             {
             case '1':
                 // Open the configuration file
                 Status = Root->Open(Root, &File, CONFIG_FILE_NAME, EFI_FILE_MODE_READ | EFI_FILE_MODE_WRITE, 0);
                 if (EFI_ERROR(Status))
                 {
                     Print(L"Error opening config file: %r\n", Status);
                     Root->Close(Root);
                     FreePool(Handles);
                     return Status;
                 }
                 // Read the file content
                 Status = ReadFileContent(File, &Content, &ContentSize);
                 if (EFI_ERROR(Status))
                 {
                     Print(L"Error reading file content: %r\n", Status);
                     File->Close(File);
                     Root->Close(Root);
                     FreePool(Handles);
                     FreePool(Content);
                     return Status;
                 }
 
                 Print(L"\nFull Config File Content:\n\n%a\n", Content);
                 break;
             case '2':
                 Print(L"\nUpdating Config Values:\n\n");
                 Status = EditConfig(Argc, Argv);
                 if (EFI_ERROR(Status))
                 {
                     Print(L"Error updating config file: %r\n", Status);
                 }
                 else
                 {
                     Print(L"Config file updated successfully.\n");
                 }
                 break;
             case '3':
                 FreePool(Content);
                 File->Close(File);
                 Root->Close(Root);
                 FreePool(Handles);
                 Print(L"Exiting Parser APP.\n");
                 return EFI_SUCCESS;
                 break;
 
             default:
                 Print(L"Invalid option\n");
                 break;
             }
         }
     }
     else if (StrCmp(Argv[1], L"-bsa") == 0)
     {
         return run_bsa_logic(Argc, Argv);
     }
     else if (StrCmp(Argv[1], L"-vbsa") == 0)
     {
         return run_vbsa_logic(Argc, Argv);
     }
     else if (StrCmp(Argv[1], L"-sct") == 0)
     {
         return run_sct_logic(Argc, Argv);
     }
     else if (StrCmp(Argv[1], L"-sbsa") == 0)
     {
         return run_sbsa_logic(Argc, Argv);
     }
     else if (StrCmp(Argv[1], L"-scrt") == 0)
     {
         return run_scrt_logic(Argc, Argv);
     }
     else if (StrCmp(Argv[1], L"-bbsr_sct") == 0)
     {
         return run_bbsr_sct_logic(Argc, Argv);
     }
     else
     {
         Print(L"Usage: parser.efi [options]\n");
         Print(L"Options:\n");
         Print(L"  -bsa   Run BSA-specific logic\n");
         Print(L"  -vbsa  Run VBSA-specific logic\n");
         Print(L"  -sct   Run SCT-specific logic\n");
         Print(L"  -sbsa  Run SBSA-specific logic\n");
         Print(L"  -scrt   Run SCRT-specific logic\n");
         Print(L"  -bbsr_sct   Run BBSR-SCT logic\n");
         Print(L"  -automation  Run automation-specific logic\n");
     }
 
     return EFI_SUCCESS;
 }
