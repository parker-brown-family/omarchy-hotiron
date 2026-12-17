import QtQuick

// The ids of the loaded pages. Adding or dropping one leaves the others' views alone;
// a plain list would tear down and reload every page each time.
ListModel {
  function sync(ids) {
    for (var i = count - 1; i >= 0; i--) if (ids.indexOf(get(i).key) < 0) remove(i)
    ids.forEach(function(id) { for (var j = 0; j < count; j++) if (get(j).key === id) return; append({ key: id }) })
  }
}
