package NullableReturn;
use strict;
use warnings FATAL => 'all';
use Exporter 'import';
use ReturnedValue qw(mask);
our @EXPORT_OK=qw(propose);
my $id=qr/[A-Za-z_][A-Za-z_0-9]*/;

sub close_at {
    my ($text,$first,$open,$close)=@_;
    my $depth=1;
    pos($text)=$first+1;
    while ($text=~/([\Q$open$close\E])/g) {
        $depth+=$1 eq $open ? 1 : -1;
        return $-[0] if !$depth;
    }
    return;
}

sub definitions {
    my ($text,$name)=@_;
    my @out;
    while ($text=~/(?<![\w.\$])\Q$name\E\s*\(/g) {
        my ($start,$paren)=($-[0],$+[0]-1);
        my $end=close_at($text,$paren,'(',')');
        next unless defined $end;
        my $tail=substr($text,$end+1);
        next unless $tail=~/^\s*(?:throws\s+[\w.,\s]+)?\{/;
        my $begin=$end+$+[0];
        my $stop=close_at($text,$begin,'{','}');
        next unless defined $stop;
        my $head=substr($text,0,$start);
        my $line=1+($head=~tr/\n//);
        push @out,[$line,$begin+1,$stop];
    }
    return @out;
}

sub nullable {
    my ($body)=@_;
    return 'direct' if $body=~/\breturn\s+null\s*;/;
    while ($body=~/\breturn\s+($id)\s*;/g) {
        my ($var,$before)=($1,substr($body,0,$-[0]));
        next unless $before=~/(?<![\w.\$])\Q$var\E\s*=\s*null\s*;/;
        my $tail=substr($before,$+[0]);
        next if $tail=~/(?:checkNotNull|requireNonNull)\s*\(\s*\Q$var\E\b/;
        next if $tail=~/\bif\s*\(\s*(?:\Q$var\E\s*==\s*null|null\s*==\s*\Q$var\E)\s*\)\s*\{?\s*(?:throw|return)\b/;
        my ($depth,$overwritten)=(0,0);
        while ($tail=~/([{}])|(?<![\w.\$])\Q$var\E\s*=(?!=)/g) {
            if (defined $1) { $depth+=$1 eq '{'?1:-1 }
            elsif ($depth<=0) { $overwritten=1 }
        }
        return 'local' unless $overwritten || $depth;
    }
    return;
}

sub propose {
    my ($source,$frame)=@_;
    my ($pkg,$stem,$method,$line)=@$frame;
    my $code=mask($source);
    return unless $line>0 && $line<@$code;
    my $text=join("\n",@$code[1..$#$code]);
    return unless $text=~/^\s*package\s+\Q$pkg\E\s*;/m;
    my $offset=length(join("\n",@$code[1..$line-1]))+($line>1?1:0);
    my $at=$code->[$line];
    my @enclosing=grep { $_->[1]<=$offset+length($at) && $offset<$_->[2] } definitions($text,$method);
    return unless @enclosing==1;
    my $begin=$enclosing[0][1];
    my %calls;
    while ($at=~/(?<![\w.\$])($id)\s*\./g) {
        my ($var,$stop)=($1,$offset+$-[0]);
        next if $stop<$begin;
        my $before=substr($text,$begin,$stop-$begin);
        while ($before=~/(?<![\w.\$])\Q$var\E\s*=(?!=)\s*(?:this\s*\.\s*)?($id)\s*\(/g) {
            my ($name,$op)=($1,$+[0]-1);
            next if $name eq $method;
            my $end=close_at($before,$op,'(',')');
            next unless defined $end && substr($before,$end+1)=~/^\s*;/;
            $calls{$name}=1;
        }
    }
    for my $name (sort keys %calls) {
        my @defs=definitions($text,$name);
        next unless @defs==1;
        my ($decl,$start,$stop)=@{$defs[0]};
        my $kind=nullable(substr($text,$start,$stop-$start));
        $calls{$name}=[$name,$decl,$kind//'other'];
    }
    return map { $calls{$_} } grep { ref $calls{$_} } sort keys %calls;
}
1;
