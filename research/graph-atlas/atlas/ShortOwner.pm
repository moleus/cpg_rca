package ShortOwner;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
our @EXPORT_OK = qw(templates owners);

sub templates {
    my ($blob) = @_;
    my $line = 0;
    my @out;
    for (split /\r\n?|\n/,$blob) {
        ++$line;
        next unless /^\s*(?:[\w.]+\.)?(?:log|print)?(info|warn|error|debug|trace|fatal)\s*\(\s*(?:\w+\s*,\s*)?"([^"\\]+)"\s*\+\s*\w+\s*\+\s*"([^"\\]+)"\s*\)\s*;\s*$/i;
        my ($level,$prefix,$suffix) = (uc $1,$2,$3);
        my %words = map {$_=>1} (lc("$prefix $suffix") =~ /[a-z0-9]+/g);
        next unless keys %words == 2 && !grep { length($_)<4 } keys %words;
        push @out,[$line,$level,$prefix,$suffix];
    }
    return \@out;
}

sub owners {
    my ($sites,$logs) = @_;
    my (%matched,%found);
    my ($events,$ambiguous) = (0,0);
    for my $text (@$logs) {
        next unless $text =~ /\b(TRACE|DEBUG|INFO|WARN(?:ING)?|ERROR|FATAL)\b(.*)/;
        my ($observed,$body) = ($1,$2);
        my @keys;
        for my $key (keys %$sites) {
            my ($level,$prefix,$suffix) = @{$sites->{$key}};
            next unless $level eq $observed && $body =~ /\Q$prefix\E.+?\Q$suffix\E/;
            push @keys,$key;
            $matched{$key} = 1;
        }
        next unless @keys;
        ++$events;
        if (@keys!=1 || !$sites->{$keys[0]}[3]) { ++$ambiguous; next }
        my $r = $sites->{$keys[0]}[3];
        next unless $r->{production} && !($r->{all_role} & 1);
        $found{$r->{id}} = $r;
    }
    return (\%found,$events,scalar(keys %matched),$ambiguous);
}
1;
