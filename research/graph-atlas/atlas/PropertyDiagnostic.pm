package PropertyDiagnostic;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(properties tier);
my $id=qr/[A-Za-z_][A-Za-z0-9_]*/;

sub properties {
    my ($logs,$headers)=@_;
    my %accepted;
    for my $l (@$logs,@$headers) {
        next if $l=~/^\s*Suppressed:/;
        next unless $l=~/(?:^|\s)(?:[\w.]+\.)?UnrecognizedPropertyException:\s+Unrecognized field "($id)"\s+\(class ((?:$id\.)+$id)\)(?=,|\s|$)/;
        my ($property,$owner)=($1,$2);
        my ($pkg,$name)=$owner=~/^(.*)\.([^.]+)$/;
        $pkg=~s{\.}{/}g;
        $accepted{"$owner/$property"}=[$pkg,$name,ucfirst($property)];
    }
    return [@accepted{sort keys %accepted}];
}

sub tier {
    my ($method,$events)=@_;
    return 0 unless $method=~m{^(.*)/([^/]+)\.java:\d+-\d+ ((?:is|get)$id)$};
    my ($dir,$stem,$getter)=($1,$2,$3);
    my $best=0;
    for my $e (@$events) {
        my ($pkg,$class,$suffix)=@$e;
        next unless $getter eq "is$suffix" || $getter eq "get$suffix";
        next if $stem eq $class;
        return 2 if $dir=~m{(?:^|/)\Q$pkg\E$};
        $best=1;
    }
    return $best;
}
1;
