/** Short names for the generated types. The backend is the only place that defines them. */
import type { components } from "./schema";

type Schemas = components["schemas"];

export type Place = Schemas["PlaceResponse"];
export type Units = Schemas["Units"];
export type Condition = Schemas["ConditionResponse"];
export type ConditionCode = Schemas["ConditionCode"];
export type CurrentWeather = Schemas["CurrentWeatherResponse"];
export type Forecast = Schemas["ForecastResponse"];
export type ForecastDay = Schemas["ForecastDayResponse"];
export type ForecastStep = Schemas["ForecastStepResponse"];
export type Wind = Schemas["WindResponse"];
export type WeatherMeta = Schemas["WeatherMeta"];
export type Favourite = Schemas["FavouriteResponse"];
export type HistoryEntry = Schemas["HistoryEntryResponse"];
export type User = Schemas["UserResponse"];
export type Problem = Schemas["Problem"];
export type Credentials = Schemas["LoginRequest"];
export type Coordinates = Pick<Place, "latitude" | "longitude">;
