import * as migration_20261006_083430_initial from './20261006_083430_initial';
import * as migration_20261006_084423_gallery_columns from './20261006_084423_gallery_columns';
import * as migration_20261019_061412_s3_storage from './20261019_061412_s3_storage';
import * as migration_20261104_125754_examinations_circulars_media from './20261104_125754_examinations_circulars_media';
import * as migration_20261110_062720_faculty_cms from './20261110_062720_faculty_cms';
import * as migration_20261110_faculty_seed from './20261110_faculty_seed';
import * as migration_20261110_october_circulars from './20261110_october_circulars';
import * as migration_20261118_harika_patnala_full_profile from './20261118_harika_patnala_full_profile';
import * as migration_20261121_084009_banners_schedule from './20261121_084009_banners_schedule';
import * as migration_20261121_095346_research_downloads from './20261121_095346_research_downloads';
import * as migration_20261121_banners_seed from './20261121_banners_seed';
import * as migration_20261121_research_downloads_seed from './20261121_research_downloads_seed';
import * as migration_20261208_csit_it_faculty_profiles from './20261208_csit_it_faculty_profiles';
import * as migration_20261208_faculty_sheet_sync from './20261208_faculty_sheet_sync';
import * as migration_20261211_prameela_naga_profile from './20261211_prameela_naga_profile';
import * as migration_20261217_090000_chronicles_cms from './20261217_090000_chronicles_cms';

export const migrations = [
  {
    up: migration_20261006_083430_initial.up,
    down: migration_20261006_083430_initial.down,
    name: '20261006_083430_initial',
  },
  {
    up: migration_20261006_084423_gallery_columns.up,
    down: migration_20261006_084423_gallery_columns.down,
    name: '20261006_084423_gallery_columns',
  },
  {
    up: migration_20261019_061412_s3_storage.up,
    down: migration_20261019_061412_s3_storage.down,
    name: '20261019_061412_s3_storage',
  },
  {
    up: migration_20261104_125754_examinations_circulars_media.up,
    down: migration_20261104_125754_examinations_circulars_media.down,
    name: '20261104_125754_examinations_circulars_media',
  },
  {
    up: migration_20261110_062720_faculty_cms.up,
    down: migration_20261110_062720_faculty_cms.down,
    name: '20261110_062720_faculty_cms',
  },
  {
    up: migration_20261110_faculty_seed.up,
    down: migration_20261110_faculty_seed.down,
    name: '20261110_faculty_seed',
  },
  {
    up: migration_20261110_october_circulars.up,
    down: migration_20261110_october_circulars.down,
    name: '20261110_october_circulars',
  },
  {
    up: migration_20261118_harika_patnala_full_profile.up,
    down: migration_20261118_harika_patnala_full_profile.down,
    name: '20261118_harika_patnala_full_profile',
  },
  {
    up: migration_20261121_084009_banners_schedule.up,
    down: migration_20261121_084009_banners_schedule.down,
    name: '20261121_084009_banners_schedule',
  },
  {
    up: migration_20261121_095346_research_downloads.up,
    down: migration_20261121_095346_research_downloads.down,
    name: '20261121_095346_research_downloads',
  },
  {
    up: migration_20261121_banners_seed.up,
    down: migration_20261121_banners_seed.down,
    name: '20261121_banners_seed'
  },
  {
    up: migration_20261121_research_downloads_seed.up,
    down: migration_20261121_research_downloads_seed.down,
    name: '20261121_research_downloads_seed',
  },
  {
    up: migration_20261208_csit_it_faculty_profiles.up,
    down: migration_20261208_csit_it_faculty_profiles.down,
    name: '20261208_csit_it_faculty_profiles',
  },
  {
    up: migration_20261208_faculty_sheet_sync.up,
    down: migration_20261208_faculty_sheet_sync.down,
    name: '20261208_faculty_sheet_sync',
  },
  {
    up: migration_20261211_prameela_naga_profile.up,
    down: migration_20261211_prameela_naga_profile.down,
    name: '20261211_prameela_naga_profile',
  },
  {
    up: migration_20261217_090000_chronicles_cms.up,
    down: migration_20261217_090000_chronicles_cms.down,
    name: '20261217_090000_chronicles_cms',
  },
];

