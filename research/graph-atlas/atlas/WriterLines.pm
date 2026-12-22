package WriterLines;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK=qw(line_counts);

sub line_counts {
    my ($rows)=@_;
    my (%lines,%max);
    for my $r (@$rows) {
        next unless $r->{kind} eq 'same' || $r->{kind} eq 'different';
        for my $field (qw(reader writer read_line write_line read_getter write_getter)) {
            die $field unless $r->{$field}=~/^[1-9]\d*$/;
        }
        die 'identity' unless ($r->{kind} eq 'same')==($r->{read_getter}==$r->{write_getter});
        my $pair=join '/',@$r{qw(reader read_line read_getter write_getter writer)};
        my $set=($lines{$pair}//={});
        $set->{$r->{write_line}}=1;
        my $n=keys %$set;
        my $ref=($max{$r->{kind}}//={});
        $ref->{$r->{writer}}=$n if ($ref->{$r->{writer}}//0)<$n;
    }
    return \%max;
}
1;
