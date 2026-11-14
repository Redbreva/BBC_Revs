//! Replays golden snapshots of the Python routines' calls (state in and
//! state out, recorded from the proved Python game) through the Rust
//! routines and reports every difference. `acornsoft_revs --replay FILE.bin`
//! (the file gunzipped).

#![allow(non_snake_case)]

use crate::game::*;
use crate::state::GameState;
use std::collections::BTreeMap;

const STATE: usize = 65536 * 2 + 10 + FIELDS * 2 + 40;

const FIELDS: usize = 38;
fn routine(name: &str) -> Option<fn(&mut GameState)> {
    Some(match name {
        "HideObject" => car_geometry::HideObject as fn(&mut GameState),
        "SetObjectStatus" => car_geometry::SetObjectStatus as fn(&mut GameState),
        "HideAllCars" => car_geometry::HideAllCars as fn(&mut GameState),
        "HalveCoordinate" => car_geometry::HalveCoordinate as fn(&mut GameState),
        "SetObjectDetails" => car_geometry::SetObjectDetails as fn(&mut GameState),
        "CheckForContact_minus2" => car_geometry::CheckForContact_minus2 as fn(&mut GameState),
        "CheckForContact" => car_geometry::CheckForContact as fn(&mut GameState),
        "MovePlayer" => car_geometry::MovePlayer as fn(&mut GameState),
        "MovePlayerOnTrack" => car_geometry::MovePlayerOnTrack as fn(&mut GameState),
        "GetObjPitchAngle_minus2" => car_geometry::GetObjPitchAngle_minus2 as fn(&mut GameState),
        "GetObjPitchAngle" => car_geometry::GetObjPitchAngle as fn(&mut GameState),
        "CheckForCrash" => car_geometry::CheckForCrash as fn(&mut GameState),
        "GetObjYawAngle_minus2" => car_geometry::GetObjYawAngle_minus2 as fn(&mut GameState),
        "GetObjYawAngle" => car_geometry::GetObjYawAngle as fn(&mut GameState),
        "GetSegmentYawAngle" => car_geometry::GetSegmentYawAngle as fn(&mut GameState),
        "GetObjectAngles_minus2" => car_geometry::GetObjectAngles_minus2 as fn(&mut GameState),
        "GetObjectAngles" => car_geometry::GetObjectAngles as fn(&mut GameState),
        "BuildRoadSign" => car_geometry::BuildRoadSign as fn(&mut GameState),
        "GetSectionAngles" => car_geometry::GetSectionAngles as fn(&mut GameState),
        "GetSegmentAngles" => car_geometry::GetSegmentAngles as fn(&mut GameState),
        "MoveCars" => car_geometry::MoveCars as fn(&mut GameState),
        "GetTrackAndMarkers" => car_geometry::GetTrackAndMarkers as fn(&mut GameState),
        "gtrm2_plus6" => car_geometry::gtrm2_plus6 as fn(&mut GameState),
        "BuildVisibleCar" => car_geometry::BuildVisibleCar as fn(&mut GameState),
        "BuildCarObjects" => car_geometry::BuildCarObjects as fn(&mut GameState),
        "BuildPlayerCar" => car_geometry::BuildPlayerCar as fn(&mut GameState),
        "ProcessContact" => car_geometry::ProcessContact as fn(&mut GameState),
        "MoveAndDrawCars" => car_geometry::MoveAndDrawCars as fn(&mut GameState),
        "TurnPlayerAround" => car_geometry::TurnPlayerAround as fn(&mut GameState),
        "ChangeDirection" => car_geometry::ChangeDirection as fn(&mut GameState),
        "MovePlayerForward" => car_geometry::MovePlayerForward as fn(&mut GameState),
        "MovePlayerBack" => car_geometry::MovePlayerBack as fn(&mut GameState),
        "MovePlayerSegment" => car_geometry::MovePlayerSegment as fn(&mut GameState),
        "PlaceCarsOnTrack" => car_geometry::PlaceCarsOnTrack as fn(&mut GameState),
        "CheckVergeOnScreen" => drawing::CheckVergeOnScreen as fn(&mut GameState),
        "UpdateBackground" => drawing::UpdateBackground as fn(&mut GameState),
        "GetScreenAddress_minus2" => drawing::GetScreenAddress_minus2 as fn(&mut GameState),
        "GetScreenAddress" => drawing::GetScreenAddress as fn(&mut GameState),
        "EraseRevCounter" => drawing::EraseRevCounter as fn(&mut GameState),
        "MapSegmentsToLines" => drawing::MapSegmentsToLines as fn(&mut GameState),
        "SetVergeBackground" => drawing::SetVergeBackground as fn(&mut GameState),
        "AnimateTyres" => drawing::AnimateTyres as fn(&mut GameState),
        "DrawCarInMirror" => drawing::DrawCarInMirror as fn(&mut GameState),
        "ShowStartingLights" => drawing::ShowStartingLights as fn(&mut GameState),
        "ScaleObject" => drawing::ScaleObject as fn(&mut GameState),
        "GetTyreDashEdge" => drawing::GetTyreDashEdge as fn(&mut GameState),
        "FillAfterObject" => drawing::FillAfterObject as fn(&mut GameState),
        "UpdateMirrors" => drawing::UpdateMirrors as fn(&mut GameState),
        "DrawRevCounter" => drawing::DrawRevCounter as fn(&mut GameState),
        "DrawDashboardLine" => drawing::DrawDashboardLine as fn(&mut GameState),
        "GetTyreDashEdges" => drawing::GetTyreDashEdges as fn(&mut GameState),
        "FillInsideObject" => drawing::FillInsideObject as fn(&mut GameState),
        "CopyTyreDashEdges" => drawing::CopyTyreDashEdges as fn(&mut GameState),
        "UpdateDashboard" => drawing::UpdateDashboard as fn(&mut GameState),
        "StopDrawingEdge" => drawing::StopDrawingEdge as fn(&mut GameState),
        "DrawVergeByteLeft" => drawing::DrawVergeByteLeft as fn(&mut GameState),
        "DrawVergeByteRight" => drawing::DrawVergeByteRight as fn(&mut GameState),
        "DrawSteepToRight" => drawing::DrawSteepToRight as fn(&mut GameState),
        "DrawSteepToLeft" => drawing::DrawSteepToLeft as fn(&mut GameState),
        "DrawShallowToRight" => drawing::DrawShallowToRight as fn(&mut GameState),
        "DrawShallowToLeft" => drawing::DrawShallowToLeft as fn(&mut GameState),
        "DrawSegmentEdge" => drawing::DrawSegmentEdge as fn(&mut GameState),
        "DrawVergeEdge" => drawing::DrawVergeEdge as fn(&mut GameState),
        "DrawTrackLine" => drawing::DrawTrackLine as fn(&mut GameState),
        "DrawTrackBytes" => drawing::DrawTrackBytes as fn(&mut GameState),
        "DrawTrack" => drawing::DrawTrack as fn(&mut GameState),
        "DrawTrackView" => drawing::DrawTrackView as fn(&mut GameState),
        "ZeroTimer" => drivers::ZeroTimer as fn(&mut GameState),
        "ClearTotalRaceTime" => drivers::ClearTotalRaceTime as fn(&mut GameState),
        "ResetBestLapTime" => drivers::ResetBestLapTime as fn(&mut GameState),
        "GetPositionAhead" => drivers::GetPositionAhead as fn(&mut GameState),
        "GetPositionBehind" => drivers::GetPositionBehind as fn(&mut GameState),
        "SwapDriverPosition" => drivers::SwapDriverPosition as fn(&mut GameState),
        "GetDriverAddress" => drivers::GetDriverAddress as fn(&mut GameState),
        "ResetBestLapTimes" => drivers::ResetBestLapTimes as fn(&mut GameState),
        "AddTimeToTimer" => drivers::AddTimeToTimer as fn(&mut GameState),
        "CompareCarSegments" => drivers::CompareCarSegments as fn(&mut GameState),
        "CompareSegments" => drivers::CompareSegments as fn(&mut GameState),
        "UpdateLaps" => drivers::UpdateLaps as fn(&mut GameState),
        "SetPlayerPositions" => drivers::SetPlayerPositions as fn(&mut GameState),
        "AddRacePoints" => drivers::AddRacePoints as fn(&mut GameState),
        "SetDriverSpeed" => drivers::SetDriverSpeed as fn(&mut GameState),
        "AwardRacePoints" => drivers::AwardRacePoints as fn(&mut GameState),
        "SortDrivers" => drivers::SortDrivers as fn(&mut GameState),
        "InitialiseDrivers" => drivers::InitialiseDrivers as fn(&mut GameState),
        "ProcessOvertaking" => drivers::ProcessOvertaking as fn(&mut GameState),
        "PushCarOffTrack" => drivers::PushCarOffTrack as fn(&mut GameState),
        "ScaleWingSettings" => driving_model::ScaleWingSettings as fn(&mut GameState),
        "ThrobRevsNoTorque" => driving_model::ThrobRevsNoTorque as fn(&mut GameState),
        "SetRevsNoTorque" => driving_model::SetRevsNoTorque as fn(&mut GameState),
        "ZeroEngineTorque" => driving_model::ZeroEngineTorque as fn(&mut GameState),
        "SetEngineTorque" => driving_model::SetEngineTorque as fn(&mut GameState),
        "AddCoords" => driving_model::AddCoords as fn(&mut GameState),
        "SubtractCoords" => driving_model::SubtractCoords as fn(&mut GameState),
        "MultiplyCoords" => driving_model::MultiplyCoords as fn(&mut GameState),
        "MultiplyCoords_plus7" => driving_model::MultiplyCoords_plus7 as fn(&mut GameState),
        "AddSteeringForce" => driving_model::AddSteeringForce as fn(&mut GameState),
        "ApplyLimitThrottle" => driving_model::ApplyLimitThrottle as fn(&mut GameState),
        "ApplyLimitAndSign" => driving_model::ApplyLimitAndSign as fn(&mut GameState),
        "lims1" => driving_model::lims1 as fn(&mut GameState),
        "CalcRevsNoTorque_minus2" => driving_model::CalcRevsNoTorque_minus2 as fn(&mut GameState),
        "CalcRevsNoTorque" => driving_model::CalcRevsNoTorque as fn(&mut GameState),
        "ProcessEngineStart" => driving_model::ProcessEngineStart as fn(&mut GameState),
        "ApplyVergeJump" => driving_model::ApplyVergeJump as fn(&mut GameState),
        "ApplyBounce" => driving_model::ApplyBounce as fn(&mut GameState),
        "SquealTyres" => driving_model::SquealTyres as fn(&mut GameState),
        "UpdateVelocity" => driving_model::UpdateVelocity as fn(&mut GameState),
        "ApplyDeltas" => driving_model::ApplyDeltas as fn(&mut GameState),
        "ApplySteeringSpeed" => driving_model::ApplySteeringSpeed as fn(&mut GameState),
        "ApplySteeringForce" => driving_model::ApplySteeringForce as fn(&mut GameState),
        "ApplySpinYaw" => driving_model::ApplySpinYaw as fn(&mut GameState),
        "RotateCoordToCar" => driving_model::RotateCoordToCar as fn(&mut GameState),
        "RotateCarToCoord" => driving_model::RotateCarToCoord as fn(&mut GameState),
        "RotateVector" => driving_model::RotateVector as fn(&mut GameState),
        "ApplyWingBalance" => driving_model::ApplyWingBalance as fn(&mut GameState),
        "GetTyreForces" => driving_model::GetTyreForces as fn(&mut GameState),
        "ScaleTyreForces" => driving_model::ScaleTyreForces as fn(&mut GameState),
        "ApplyEngine" => driving_model::ApplyEngine as fn(&mut GameState),
        "ApplyGrassOrTrack" => driving_model::ApplyGrassOrTrack as fn(&mut GameState),
        "ApplySkidForces" => driving_model::ApplySkidForces as fn(&mut GameState),
        "ApplyTyreForces" => driving_model::ApplyTyreForces as fn(&mut GameState),
        "ScaleCarInSegment" => driving_model::ScaleCarInSegment as fn(&mut GameState),
        "ApplyTyresAndSkids" => driving_model::ApplyTyresAndSkids as fn(&mut GameState),
        "ApplyElevation" => driving_model::ApplyElevation as fn(&mut GameState),
        "ApplyDrivingModel" => driving_model::ApplyDrivingModel as fn(&mut GameState),
        "GetCarInSegment" => driving_model::GetCarInSegment as fn(&mut GameState),
        "Multiply8x8Signed" => extra_tracks::Multiply8x8Signed as fn(&mut GameState),
        "CalcSegmentVector" => extra_tracks::CalcSegmentVector as fn(&mut GameState),
        "UpdateDataPointers" => extra_tracks::UpdateDataPointers as fn(&mut GameState),
        "MoveToNextVector" => extra_tracks::MoveToNextVector as fn(&mut GameState),
        "SetSegmentVector" => extra_tracks::SetSegmentVector as fn(&mut GameState),
        "HookSectionFrom" => extra_tracks::HookSectionFrom as fn(&mut GameState),
        "HookFirstSegment" => extra_tracks::HookFirstSegment as fn(&mut GameState),
        "HookDataPointers" => extra_tracks::HookDataPointers as fn(&mut GameState),
        "HookSegmentVector" => extra_tracks::HookSegmentVector as fn(&mut GameState),
        "HookMoveBack" => extra_tracks::HookMoveBack as fn(&mut GameState),
        "HookForward" => extra_tracks::HookForward as fn(&mut GameState),
        "HookFlipAbsolute" => extra_tracks::HookFlipAbsolute as fn(&mut GameState),
        "Hook80Percent" => extra_tracks::Hook80Percent as fn(&mut GameState),
        "Hook80Percent_donington" => extra_tracks::Hook80Percent_donington as fn(&mut GameState),
        "HookSlopeJump" => extra_tracks::HookSlopeJump as fn(&mut GameState),
        "HookBackground" => extra_tracks::HookBackground as fn(&mut GameState),
        "HookFixHorizon" => extra_tracks::HookFixHorizon as fn(&mut GameState),
        "HookFixHorizon_nurburgring" => extra_tracks::HookFixHorizon_nurburgring as fn(&mut GameState),
        "HookFixHorizon_donington" => extra_tracks::HookFixHorizon_donington as fn(&mut GameState),
        "HookUpdateHorizon" => extra_tracks::HookUpdateHorizon as fn(&mut GameState),
        "HookFlattenHills" => extra_tracks::HookFlattenHills as fn(&mut GameState),
        "HookFlattenHills_snetterton" => extra_tracks::HookFlattenHills_snetterton as fn(&mut GameState),
        "HookFlattenHills_nurburgring" => extra_tracks::HookFlattenHills_nurburgring as fn(&mut GameState),
        "HookJoystick_brands" => extra_tracks::HookJoystick_brands as fn(&mut GameState),
        "HookJoystick_oulton" => extra_tracks::HookJoystick_oulton as fn(&mut GameState),
        "HookJoystick_donington" => extra_tracks::HookJoystick_donington as fn(&mut GameState),
        "HookJoystick_snetterton" => extra_tracks::HookJoystick_snetterton as fn(&mut GameState),
        "HookJoystick_nurburgring" => extra_tracks::HookJoystick_nurburgring as fn(&mut GameState),
        "ModifyGameCode" => extra_tracks::ModifyGameCode as fn(&mut GameState),
        "ScanKeyboard" => keyboard::ScanKeyboard as fn(&mut GameState),
        "GetADCChannel" => keyboard::GetADCChannel as fn(&mut GameState),
        "ProcessDrivingKeys" => keyboard::ProcessDrivingKeys as fn(&mut GameState),
        "GetTextInput" => keyboard::GetTextInput as fn(&mut GameState),
        "GetNumberInput" => keyboard::GetNumberInput as fn(&mut GameState),
        "GetDriverName" => keyboard::GetDriverName as fn(&mut GameState),
        "ProcessShiftedKeys" => keyboard::ProcessShiftedKeys as fn(&mut GameState),
        "CheckRestartKeys" => keyboard::CheckRestartKeys as fn(&mut GameState),
        "WaitForSpace" => keyboard::WaitForSpace as fn(&mut GameState),
        "WaitForSpaceReturn" => keyboard::WaitForSpaceReturn as fn(&mut GameState),
        "GetMenuOption" => keyboard::GetMenuOption as fn(&mut GameState),
        "GetWingSettings" => keyboard::GetWingSettings as fn(&mut GameState),
        "Delay" => main_loop::Delay as fn(&mut GameState),
        "ResetVariables" => main_loop::ResetVariables as fn(&mut GameState),
        "ProcessTime" => main_loop::ProcessTime as fn(&mut GameState),
        "FinishRace" => main_loop::FinishRace as fn(&mut GameState),
        "MainDrivingLoop" => main_loop::MainDrivingLoop as fn(&mut GameState),
        "HeadToTrack" => main_loop::HeadToTrack as fn(&mut GameState),
        "HeadToTrack_plus2" => main_loop::HeadToTrack_plus2 as fn(&mut GameState),
        "Multiply8x8" => maths::Multiply8x8 as fn(&mut GameState),
        "Multiply8x8_plus2" => maths::Multiply8x8_plus2 as fn(&mut GameState),
        "Multiply8x16" => maths::Multiply8x16 as fn(&mut GameState),
        "GetAngleInRadians" => maths::GetAngleInRadians as fn(&mut GameState),
        "Multiply16x16" => maths::Multiply16x16 as fn(&mut GameState),
        "Absolute16Bit" => maths::Absolute16Bit as fn(&mut GameState),
        "Negate16Bit" => maths::Negate16Bit as fn(&mut GameState),
        "Negate16Bit_plus2" => maths::Negate16Bit_plus2 as fn(&mut GameState),
        "Absolute8Bit" => maths::Absolute8Bit as fn(&mut GameState),
        "MultiplyBy1Point5" => maths::MultiplyBy1Point5 as fn(&mut GameState),
        "Scale16Bit" => maths::Scale16Bit as fn(&mut GameState),
        "ConvertNumberToBCD" => maths::ConvertNumberToBCD as fn(&mut GameState),
        "Multiply8x16Signed" => maths::Multiply8x16Signed as fn(&mut GameState),
        "Divide16x16" => maths::Divide16x16 as fn(&mut GameState),
        "GetRotationMatrix" => maths::GetRotationMatrix as fn(&mut GameState),
        "GetObjectDistance" => maths::GetObjectDistance as fn(&mut GameState),
        "DrawObjectEdge" => objects::DrawObjectEdge as fn(&mut GameState),
        "DrawEdge" => objects::DrawEdge as fn(&mut GameState),
        "DrawObjectEdges" => objects::DrawObjectEdges as fn(&mut GameState),
        "DrawObject" => objects::DrawObject as fn(&mut GameState),
        "DrawCarInPosition" => objects::DrawCarInPosition as fn(&mut GameState),
        "DrawCarOrSign" => objects::DrawCarOrSign as fn(&mut GameState),
        "DrawCornerMarkers" => objects::DrawCornerMarkers as fn(&mut GameState),
        "DrawCars" => objects::DrawCars as fn(&mut GameState),
        "CheckDashData" => screen_buffer::CheckDashData as fn(&mut GameState),
        "CopyDashData" => screen_buffer::CopyDashData as fn(&mut GameState),
        "SetMarker" => screen_buffer::SetMarker as fn(&mut GameState),
        "SetMarker_plus3" => screen_buffer::SetMarker_plus3 as fn(&mut GameState),
        "SetMarker_plus6" => screen_buffer::SetMarker_plus6 as fn(&mut GameState),
        "ResetTrackLines" => screen_buffer::ResetTrackLines as fn(&mut GameState),
        "SetBackground" => screen_buffer::SetBackground as fn(&mut GameState),
        "DrawGrassRight" => screen_buffer::DrawGrassRight as fn(&mut GameState),
        "DrawGrassLeft" => screen_buffer::DrawGrassLeft as fn(&mut GameState),
        "GetColour" => screen_buffer::GetColour as fn(&mut GameState),
        "DrawFence" => screen_buffer::DrawFence as fn(&mut GameState),
        "MoveHorizon" => screen_mode::MoveHorizon as fn(&mut GameState),
        "SetScreenMode7" => screen_mode::SetScreenMode7 as fn(&mut GameState),
        "KillCustomScreen" => screen_mode::KillCustomScreen as fn(&mut GameState),
        "SetCustomScreen" => screen_mode::SetCustomScreen as fn(&mut GameState),
        "ScreenHandler" => screen_mode::ScreenHandler as fn(&mut GameState),
        "Entry" => setup::Entry as fn(&mut GameState),
        "SwapCode" => setup::SwapCode as fn(&mut GameState),
        "MoveCode" => setup::MoveCode as fn(&mut GameState),
        "SetupGame" => setup::SetupGame as fn(&mut GameState),
        "CallTrackHook" => setup::CallTrackHook as fn(&mut GameState),
        "MakeSound_minus3" => sound::MakeSound_minus3 as fn(&mut GameState),
        "MakeSound" => sound::MakeSound as fn(&mut GameState),
        "DefineEnvelope" => sound::DefineEnvelope as fn(&mut GameState),
        "MakeSoundEnvelope" => sound::MakeSoundEnvelope as fn(&mut GameState),
        "FlushSoundBuffer" => sound::FlushSoundBuffer as fn(&mut GameState),
        "FlushSoundBuffers" => sound::FlushSoundBuffers as fn(&mut GameState),
        "MakeDrivingSounds" => sound::MakeDrivingSounds as fn(&mut GameState),
        "SetRowColours" => text::SetRowColours as fn(&mut GameState),
        "GetNumberFromText" => text::GetNumberFromText as fn(&mut GameState),
        "PrintHeaderChecks" => text::PrintHeaderChecks as fn(&mut GameState),
        "PrintCharacter_minus6" => text::PrintCharacter_minus6 as fn(&mut GameState),
        "PrintCharacter" => text::PrintCharacter as fn(&mut GameState),
        "PrintSpaces" => text::PrintSpaces as fn(&mut GameState),
        "PrintDriverName" => text::PrintDriverName as fn(&mut GameState),
        "PrintGearNumber" => text::PrintGearNumber as fn(&mut GameState),
        "Print2DigitBCD_minus6" => text::Print2DigitBCD_minus6 as fn(&mut GameState),
        "Print2DigitBCD" => text::Print2DigitBCD as fn(&mut GameState),
        "PrintPositionName" => text::PrintPositionName as fn(&mut GameState),
        "PrintNearestDriver" => text::PrintNearestDriver as fn(&mut GameState),
        "Print4DigitBCD" => text::Print4DigitBCD as fn(&mut GameState),
        "Print234DigitBCD" => text::Print234DigitBCD as fn(&mut GameState),
        "PrintTimer" => text::PrintTimer as fn(&mut GameState),
        "PrintBestLapTime" => text::PrintBestLapTime as fn(&mut GameState),
        "PrintLapTime" => text::PrintLapTime as fn(&mut GameState),
        "PrintLapTime_plus2" => text::PrintLapTime_plus2 as fn(&mut GameState),
        "UpdatePositionInfo" => text::UpdatePositionInfo as fn(&mut GameState),
        "PrintToken" => text::PrintToken as fn(&mut GameState),
        "PrintHeader" => text::PrintHeader as fn(&mut GameState),
        "PrintFirstLine" => text::PrintFirstLine as fn(&mut GameState),
        "PrintSecondLine" => text::PrintSecondLine as fn(&mut GameState),
        "PrintSecondLineGap" => text::PrintSecondLineGap as fn(&mut GameState),
        "PrintRaceClass" => text::PrintRaceClass as fn(&mut GameState),
        "UpdateLapTimers" => text::UpdateLapTimers as fn(&mut GameState),
        "PrintDriverPrompt" => text::PrintDriverPrompt as fn(&mut GameState),
        "PrintDriverTable" => text::PrintDriverTable as fn(&mut GameState),
        "GetSectionCoord" => track_geometry::GetSectionCoord as fn(&mut GameState),
        "CopySectionData" => track_geometry::CopySectionData as fn(&mut GameState),
        "GetPlayerIndex" => track_geometry::GetPlayerIndex as fn(&mut GameState),
        "IncSectionPointers" => track_geometry::IncSectionPointers as fn(&mut GameState),
        "SetSectionPointers" => track_geometry::SetSectionPointers as fn(&mut GameState),
        "UpdateVectorNumber" => track_geometry::UpdateVectorNumber as fn(&mut GameState),
        "GetSectionCoords" => track_geometry::GetSectionCoords as fn(&mut GameState),
        "AddVectors" => track_geometry::AddVectors as fn(&mut GameState),
        "AddScaledVector" => track_geometry::AddScaledVector as fn(&mut GameState),
        "GetSegmentVector" => track_geometry::GetSegmentVector as fn(&mut GameState),
        "MultiplyHeight" => track_geometry::MultiplyHeight as fn(&mut GameState),
        "ShuffleSectionList" => track_geometry::ShuffleSectionList as fn(&mut GameState),
        "GetFirstSegment" => track_geometry::GetFirstSegment as fn(&mut GameState),
        "SpinTrackSection" => track_geometry::SpinTrackSection as fn(&mut GameState),
        "GetSegmentDetails" => track_geometry::GetSegmentDetails as fn(&mut GameState),
        "MoveObjectBack" => track_geometry::MoveObjectBack as fn(&mut GameState),
        "GetSegmentSteering" => track_geometry::GetSegmentSteering as fn(&mut GameState),
        "MoveObjectForward" => track_geometry::MoveObjectForward as fn(&mut GameState),
        "GetSectionYawAngle" => track_geometry::GetSectionYawAngle as fn(&mut GameState),
        "GetSectionSteering" => track_geometry::GetSectionSteering as fn(&mut GameState),
        "GetVergeAndMarkers" => track_geometry::GetVergeAndMarkers as fn(&mut GameState),
        "UpdateCurveVector" => track_geometry::UpdateCurveVector as fn(&mut GameState),
        "GetTrackSegment" => track_geometry::GetTrackSegment as fn(&mut GameState),
        _ => return None,
    })
}

fn set_field(g: &mut GameState, i: usize, v: u16) {
    match i {
        0 => g.cv.segment_table = v as _,
        1 => g.cv.tyre_edge_pointer = v as _,
        2 => g.cv.tyre_edge_branch = v as _,
        3 => g.cv.tyre_edge_black = v as _,
        4 => g.cv.tyre_edge_block = v as _,
        5 => g.cv.dash_line_short_step = v as _,
        6 => g.cv.dash_line_step = v as _,
        7 => g.cv.verge_left_step_in = v as _,
        8 => g.cv.verge_right_step_in = v as _,
        9 => g.cv.verge_left_step_out = v as _,
        10 => g.cv.verge_right_step_out = v as _,
        11 => g.cv.verge_left_table = v as _,
        12 => g.cv.verge_right_table = v as _,
        13 => g.cv.steep_left_step = v as _,
        14 => g.cv.steep_right_entry = v as _,
        15 => g.cv.steep_left_entry = v as _,
        16 => g.cv.shallow_right_entry = v as _,
        17 => g.cv.shallow_left_entry = v as _,
        18 => g.cv.grass_left_op = v as _,
        19 => g.cv.grass_right_op = v as _,
        20 => g.cv.track_bytes_end_op = v as _,
        21 => g.cv.view3 = v as _,
        22 => g.cv.view4 = v as _,
        23 => g.cv.view6 = v as _,
        24 => g.cv.view8 = v as _,
        25 => g.cv.view9 = v as _,
        26 => g.cv.view13 = v as _,
        27 => g.cv.view14 = v as _,
        28 => g.cv.view15 = v as _,
        29 => g.cv.view17 = v as _,
        30 => g.cv.view20 = v as _,
        31 => g.cv.view21 = v as _,
        32 => g.cv.view22 = v as _,
        33 => g.cv.object_fill_block = v as _,
        34 => g.cv.section_angles_limit = v as _,
        35 => g.cv.object_horizon_line = v as _,
        36 => g.cv.move_code_op = v as _,
        37 => g.cv.move_code_operand = v as _,
        _ => {}
    }
}

fn get_field(g: &GameState, i: usize) -> u16 {
    match i {
        0 => g.cv.segment_table as u16,
        1 => g.cv.tyre_edge_pointer as u16,
        2 => g.cv.tyre_edge_branch as u16,
        3 => g.cv.tyre_edge_black as u16,
        4 => g.cv.tyre_edge_block as u16,
        5 => g.cv.dash_line_short_step as u16,
        6 => g.cv.dash_line_step as u16,
        7 => g.cv.verge_left_step_in as u16,
        8 => g.cv.verge_right_step_in as u16,
        9 => g.cv.verge_left_step_out as u16,
        10 => g.cv.verge_right_step_out as u16,
        11 => g.cv.verge_left_table as u16,
        12 => g.cv.verge_right_table as u16,
        13 => g.cv.steep_left_step as u16,
        14 => g.cv.steep_right_entry as u16,
        15 => g.cv.steep_left_entry as u16,
        16 => g.cv.shallow_right_entry as u16,
        17 => g.cv.shallow_left_entry as u16,
        18 => g.cv.grass_left_op as u16,
        19 => g.cv.grass_right_op as u16,
        20 => g.cv.track_bytes_end_op as u16,
        21 => g.cv.view3 as u16,
        22 => g.cv.view4 as u16,
        23 => g.cv.view6 as u16,
        24 => g.cv.view8 as u16,
        25 => g.cv.view9 as u16,
        26 => g.cv.view13 as u16,
        27 => g.cv.view14 as u16,
        28 => g.cv.view15 as u16,
        29 => g.cv.view17 as u16,
        30 => g.cv.view20 as u16,
        31 => g.cv.view21 as u16,
        32 => g.cv.view22 as u16,
        33 => g.cv.object_fill_block as u16,
        34 => g.cv.section_angles_limit as u16,
        35 => g.cv.object_horizon_line as u16,
        36 => g.cv.move_code_op as u16,
        37 => g.cv.move_code_operand as u16,
        _ => 0,
    }
}

const FIELD_NAMES: [&str; FIELDS] = ["segment_table", "tyre_edge_pointer", "tyre_edge_branch", "tyre_edge_black", "tyre_edge_block", "dash_line_short_step", "dash_line_step", "verge_left_step_in", "verge_right_step_in", "verge_left_step_out", "verge_right_step_out", "verge_left_table", "verge_right_table", "steep_left_step", "steep_right_entry", "steep_left_entry", "shallow_right_entry", "shallow_left_entry", "grass_left_op", "grass_right_op", "track_bytes_end_op", "view3", "view4", "view6", "view8", "view9", "view13", "view14", "view15", "view17", "view20", "view21", "view22", "object_fill_block", "section_angles_limit", "object_horizon_line", "move_code_op", "move_code_operand"];

struct Reader<'a> {
    d: &'a [u8],
    p: usize,
}

impl<'a> Reader<'a> {
    fn take(&mut self, n: usize) -> &'a [u8] {
        let s = &self.d[self.p..self.p + n];
        self.p += n;
        s
    }
    fn u8(&mut self) -> u8 {
        self.take(1)[0]
    }
    fn u16(&mut self) -> u16 {
        let b = self.take(2);
        b[0] as u16 | (b[1] as u16) << 8
    }
    fn u32(&mut self) -> u32 {
        let b = self.take(4);
        u32::from_le_bytes([b[0], b[1], b[2], b[3]])
    }
}

/// One recorded machine state: memory, picture, registers and flags, code values.
struct Snap {
    m: Vec<u8>,
    scr: Vec<u8>,
    regs: [u8; 10],
    fields: Vec<u16>,
    ops: [u8; 40],
    track_code: Vec<(usize, u8)>,
}

fn read_snap(r: &mut Reader) -> Snap {
    let m = r.take(65536).to_vec();
    let scr = r.take(65536).to_vec();
    let mut regs = [0u8; 10];
    regs.copy_from_slice(r.take(10));
    let fields = (0..FIELDS).map(|_| r.u16()).collect();
    let mut ops = [0u8; 40];
    ops.copy_from_slice(r.take(40));
    let n = r.u16() as usize;
    let track_code = (0..n)
        .map(|_| {
            let a = r.u16() as usize;
            (a, r.u8())
        })
        .collect();
    let _ = STATE;
    Snap { m, scr, regs, fields, ops, track_code }
}

fn load(g: &mut GameState, s: &Snap) {
    g.m.copy_from_slice(&s.m);
    g.scr.copy_from_slice(&s.scr);
    let r = &s.regs;
    g.a = r[0];
    g.x = r[1];
    g.y = r[2];
    g.s = r[3];
    g.c = r[4] != 0;
    g.z = r[5] != 0;
    g.n = r[6] != 0;
    g.v = r[7] != 0;
    g.i = r[8] != 0;
    g.up = r[9];
    for (i, &v) in s.fields.iter().enumerate() {
        set_field(g, i, v);
    }
    g.cv.draw_byte_op = s.ops;
    g.cv.track_code = s.track_code.iter().cloned().collect();
}

/// Every difference between the Rust result and the Python one.
fn compare(g: &GameState, s: &Snap) -> Vec<String> {
    let mut out = Vec::new();
    let run = |what: &str, mine: &[u8], want: &[u8], out: &mut Vec<String>| {
        let diffs: Vec<usize> = (0..mine.len()).filter(|&i| mine[i] != want[i]).collect();
        if !diffs.is_empty() {
            let shown: Vec<String> = diffs
                .iter()
                .take(12)
                .map(|&a| format!("&{a:04X} rust {:02X} python {:02X}", mine[a], want[a]))
                .collect();
            out.push(format!("{what}: {} bytes differ: {}", diffs.len(), shown.join(", ")));
        }
    };
    run("mem", &g.m, &s.m, &mut out);
    run("scr", &g.scr, &s.scr, &mut out);
    let regs = [
        g.a, g.x, g.y, g.s, g.c as u8, g.z as u8, g.n as u8, g.v as u8, g.i as u8, g.up,
    ];
    let names = ["A", "X", "Y", "S", "C", "Z", "N", "V", "I", "up"];
    for i in 0..10 {
        if regs[i] != s.regs[i] {
            out.push(format!("{} rust {:02X} python {:02X}", names[i], regs[i], s.regs[i]));
        }
    }
    for i in 0..FIELDS {
        let v = get_field(g, i);
        if v != s.fields[i] {
            out.push(format!("cv.{} rust {v:04X} python {:04X}", FIELD_NAMES[i], s.fields[i]));
        }
    }
    if g.cv.draw_byte_op != s.ops {
        out.push("cv.draw_byte_op differs".into());
    }
    out
}

pub fn run(path: &str) {
    let data = std::fs::read(path).expect("read snapshots");
    let mut r = Reader { d: &data, p: 0 };
    std::panic::set_hook(Box::new(|_| {}));
    let mut stats: BTreeMap<String, (u32, u32, u32, Vec<String>)> = BTreeMap::new();
    let mut g = Box::new(GameState::new());
    // The track whose routines the recording used (the file name says)
    for t in ["BrandsHatch", "DoningtonPark", "OultonPark", "Snetterton", "Nurburgring"] {
        if path.contains(t) || path.contains(&t.to_lowercase()[..5]) {
            g.track = crate::gamedata::track_from_name(t).unwrap_or(g.track);
        }
    }
    // A recording made with the post-1.00 switches on (the Revs+ CAS session,
    // tools/verify_cas.py) is replayed with them on
    if path.contains("CAS") {
        crate::extras::set_all(true);
    }
    while r.p < data.len() {
        let n = r.u8() as usize;
        let name = String::from_utf8_lossy(r.take(n)).to_string();
        let nio = r.u32() as usize;
        let io: Vec<(u8, Vec<u8>)> = (0..nio)
            .map(|_| {
                let k = r.u8();
                let n = r.u8() as usize;
                (k, r.take(n).to_vec())
            })
            .collect();
        let pre = read_snap(&mut r);
        let post = read_snap(&mut r);
        let st = stats.entry(name.clone()).or_default();
        st.0 += 1;
        let Some(f) = routine(&name) else { continue };
        load(&mut g, &pre);
        let mirrored = pre.scr == pre.m;
        g.replay_mos = Some(io.iter().cloned().collect());
        g.replay_mismatch = None;
        let res = std::panic::catch_unwind(std::panic::AssertUnwindSafe(|| f(&mut g)));
        let left = g.replay_mos.take().map_or(0, |q| q.len());
        let wrote = io.iter().any(|e| e.0 == 4);
        let mut diffs = match res {
            Ok(()) => {
                // A recording made in verify mode (the CAS session) has the
                // picture mirrored into memory (scr is memory): fold what the
                // Rust wrote into its picture back into memory, as Python's
                // writes landed there
                if mirrored {
                    for a in 0..65536 {
                        if g.scr[a] != pre.scr[a] {
                            g.m[a] = g.scr[a];
                        }
                    }
                    let m = g.m;
                    g.scr.copy_from_slice(&m);
                }
                // OSWRCH's effect (the mode 7 screen) belongs to the BBC model,
                // not the routine: leave that screen out where it was used
                if wrote {
                    g.scr[0x7C00..0x8000].copy_from_slice(&post.scr[0x7C00..0x8000]);
                }
                let mut d = compare(&g, &post);
                if let Some(m) = g.replay_mismatch.take() {
                    d.insert(0, format!("MOS: {m}"));
                }
                if left > 0 {
                    d.insert(0, format!("MOS: {left} recorded calls not made"));
                }
                d
            }
            Err(e) => {
                let msg = e
                    .downcast_ref::<String>()
                    .cloned()
                    .or_else(|| e.downcast_ref::<&str>().map(|s| s.to_string()))
                    .unwrap_or_else(|| "panic (jump?)".into());
                vec![format!("PANIC {msg}")]
            }
        };
        if !diffs.is_empty() {
            st.1 += 1;
            if io.iter().any(|e| e.0 != 1 && e.0 != 5) {
                st.2 += 1;
            }
            if st.3.len() < 3 {
                diffs.insert(0, format!("call {} (A={:02X} X={:02X} Y={:02X})", st.0, pre.regs[0], pre.regs[1], pre.regs[2]));
                st.3.push(diffs.join("\n      "));
            }
        }
    }
    let _ = std::panic::take_hook();
    let mut bad = 0;
    for (name, (calls, fails, mos, first)) in &stats {
        if *fails > 0 {
            bad += 1;
            println!("FAIL {name}: {fails} of {calls} calls differ ({mos} with MOS calls)");
            for f in first {
                println!("    {f}");
            }
        }
    }
    let total: u32 = stats.values().map(|s| s.0).sum();
    println!("{} routines, {total} calls, {bad} routines differ", stats.len());
}
