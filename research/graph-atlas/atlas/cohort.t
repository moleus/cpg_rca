use strict;
use warnings FATAL => 'all';
use Test::More;
use File::Temp qw(tempdir);
use FindBin;
use lib $FindBin::Bin;
use Cohort ();
chdir "$FindBin::Bin/.." or die $!;
my %size=(fifteenth=>91,sixteenth=>27,seventeenth=>81);
for my $w (sort keys %size) {
    is(Cohort::size($w,"$w.json",'results'),$size{$w},"$w linked pairs");
}
my $d=tempdir(CLEANUP=>1);
my %table;
for my $t (qw(cohort link pairs)) {
    open my $h,'<',"results/seventeenth-$t.csv" or die $!;
    $table{$t}=[<$h>];
    close $h or die $!;
}
sub trial {
    my ($changed,$transform,$expected,$label)=@_;
    for my $t (keys %table) {
        my @lines=@{$table{$t}};
        $transform->(\@lines) if $t eq $changed;
        open my $o,'>',"$d/check-$t.csv" or die $!;
        print $o @lines;
        close $o or die $!;
    }
    eval { Cohort::size('check','seventeenth.json',$d) };
    like($@,$expected,$label);
}
trial('pairs',sub { pop @{$_[0]} },qr/missing pairs/,'missing case');
trial('pairs',sub { push @{$_[0]}, $_[0][1] },qr/duplicate/,'duplicate case');
trial('pairs',sub { $_[0][1]=~s/,carbondata,/,eagle,/ },qr/pair/,'wrong repository');
trial('link',sub { @{$_[0]}=grep {!/^CTAKES,/} @{$_[0]} },qr/CTAKES link/,'missing zero case project');
trial('link',sub { $_[0][1]=~s/,102,/,9000,/ },qr/with_logs/,'impossible funnel');
trial('cohort',sub { $_[0][1]=~s/,1720,/,1719,/ },qr/identity/,'partial collection');
done_testing;
